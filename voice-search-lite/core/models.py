"""임베딩·리랭커 모델. 환경 변수(.env)만 바꾸면 API 모델과 내 컴퓨터 모델을 오갈 수 있다.

  EMBED_PROVIDER=api    OpenAI 호환 POST {EMBED_BASE_URL}/embeddings  (EMBED_API_KEY, EMBED_MODEL)
  EMBED_PROVIDER=local  sentence-transformers 모델 (EMBED_MODEL, 예: jinaai/jina-embeddings-v4, BAAI/bge-m3)
  가벼운(글카 없이 CPU) 예: EMBED_MODEL=intfloat/multilingual-e5-small, RERANK_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
  EMBED_TASK=retrieval  jina v4 전용(retrieval | text-matching). peft 0.15.x·transformers 4.52 필요(새 버전은 어댑터를 못 읽음)
  MODEL_DEVICE=cpu      로컬 모델 장치(cpu | mps | cuda). 비우면 자동
  EMBED_DIM=1024        차원 줄이기(Matryoshka). 서버에 올려 두는 벡터의 메모리가 차원 수만큼 준다
  EMBED_PROVIDER=off    벡터 검색을 끈다(BM25만)

  RERANK_PROVIDER=api   Jina·Cohere 형식 POST {RERANK_BASE_URL}/rerank (RERANK_API_KEY, RERANK_MODEL)
  RERANK_PROVIDER=local sentence-transformers CrossEncoder (RERANK_MODEL, 예: BAAI/bge-reranker-v2-m3)
  RERANK_PROVIDER=off   리랭커를 끈다
키는 환경 변수에서만 읽는다. 외부 API는 비용이 드니 팀 일정 전에는 켜지 않는다.
"""
from __future__ import annotations

import contextlib
import math
import os
import queue
import threading
from concurrent.futures import Future
from functools import lru_cache

import httpx


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default  # .env의 빈 값은 기본값으로


def _device():
    return _env("MODEL_DEVICE") or None


def _dtype() -> dict:
    """EMBED_DTYPE=float16 등: 큰 모델(jina v4 4B)을 반 크기로 올려 메모리가 모자라 멈추지 않게."""
    name = _env("EMBED_DTYPE")
    if not name:
        return {}
    import torch
    return {"torch_dtype": getattr(torch, name)}


def _local_import(what: str):
    try:
        import sentence_transformers
    except ImportError as e:
        raise RuntimeError(f"로컬 {what} 모델에는 sentence-transformers가 필요해요 (uv pip install sentence-transformers)") from e
    return sentence_transformers


def _set_threads():
    if _env("MODEL_THREADS"):  # 프로세스마다 모든 코어를 쓰려고 다투지 않게 고정 (해결방안 P4)
        import torch
        torch.set_num_threads(int(_env("MODEL_THREADS")))


class _Together:
    """동시에 들어온 질문을 묶어 계산한다. 일부러 기다리지 않는다: 앞 묶음을 계산하는 동안 쌓인 만큼만 묶는다."""

    def __init__(self, compute, tokens: int = 256):
        self.compute, self.tokens, self.waiting = compute, tokens, queue.SimpleQueue()
        threading.Thread(target=self._work, daemon=True).start()  # 2개로 늘리면 CPU를 60% 더 쓰고 동시 8명에서는 더 느렸다

    def __call__(self, ids: list[int]) -> Future:
        answer = Future()
        answer.set_running_or_notify_cancel()  # 기다리던 요청이 취소돼도 답은 취소되지 않는다: 같은 질문이 같이 쓴다
        self.waiting.put((ids, answer))
        return answer

    def _work(self):
        while True:
            batch = [self.waiting.get()]
            with contextlib.suppress(queue.Empty):
                while sum(len(ids) for ids, _ in batch) < self.tokens:  # 긴 질문이 몰려도 메모리가 튀지 않게
                    batch.append(self.waiting.get_nowait())
            try:
                vecs = self.compute([ids for ids, _ in batch])
            except Exception as e:  # 이 스레드가 죽으면 뒤의 질문이 끝없이 기다린다
                for _, answer in batch:
                    answer.set_exception(e)
            else:
                for (_, answer), v in zip(batch, vecs):
                    answer.set_result(v)


class Embedder:
    def __init__(self):
        self.provider = _env("EMBED_PROVIDER", "off")
        self.model = _env("EMBED_MODEL")
        self.together = None
        self.dim = int(_env("EMBED_DIM", "0") or 0)
        self.name = f"{self.provider}:{self.model}" + (f"@{self.dim}" if self.dim else "") if self.provider != "off" else "off"
        if "jina-embeddings-v4" in self.model:
            self.name += f"/{_env('EMBED_TASK', 'retrieval')}"  # 작업이 바뀌면 다시 색인
        if self.provider == "api":
            self.base = _env("EMBED_BASE_URL", "https://api.openai.com/v1").rstrip("/")
            self.key = _env("EMBED_API_KEY")
            if not (self.key and self.model):
                raise RuntimeError("EMBED_API_KEY와 EMBED_MODEL을 정해 주세요")
        elif self.provider == "local":
            self.model = self.model or "BAAI/bge-m3"
            self._e5 = "e5" in self.model.lower() and "instruct" not in self.model.lower()
            if "multilingual-e5" in self.model.lower() and self._e5 and _device():
                self._load_e5()
            else:
                _set_threads()
                self._st = _local_import("임베딩").SentenceTransformer(self.model, trust_remote_code=True, device=_device(), model_kwargs=_dtype())
        elif self.provider != "off":
            raise RuntimeError(f"모르는 EMBED_PROVIDER: {self.provider}")

    def _load_e5(self):
        """e5는 sentence-transformers를 거치지 않고 바로 계산한다: 벡터는 같고 질문 1개의 CPU가 덜 든다."""
        import sentencepiece
        from huggingface_hub import hf_hub_download
        path = lambda f: os.path.join(self.model, f) if os.path.isdir(self.model) else hf_hub_download(self.model, f)  # noqa: E731
        self._st = self._net = self._small = None
        # transformers 토크나이저는 같은 단어표에 약 370MB를 쓴다(이쪽은 약 65MB)
        self._tok = sentencepiece.SentencePieceProcessor(model_file=path("sentencepiece.bpe.model"))
        if _device() == "cpu" and "multilingual-e5-small" in self.model.lower() and not self.dim:
            self._small = path("model.safetensors")
            self._np = None
            self.together = _Together(self._small_vectors)
        else:
            self._load_net()

    def _small_vectors(self, batch: list[list[int]]) -> list:
        if self._np is None:  # 첫 검색 때 불러온다: 색인만 할 때는 쓰지 않는다
            from .e5_small import E5Small
            self._np = E5Small(self._small)
        return self._np.vectors(batch)

    def _load_net(self):
        from transformers import AutoModel
        _set_threads()
        self._net = AutoModel.from_pretrained(self.model, **_dtype()).to(_device()).eval()

    def _ids(self, text: str) -> list[int]:
        """XLM-R 번호: <s>=0, <pad>=1, </s>=2, <unk>=3, 나머지는 sentencepiece 번호 + 1. 모두 512개까지."""
        return [0, *(i + 1 if i else 3 for i in self._tok.encode(text.strip())[:510]), 2]

    def _encode_e5(self, texts: list[str]) -> list[list[float]]:
        if self._small and len(texts) == 1:
            return [self.together(self._ids(texts[0])).result().tolist()]
        import torch
        if self._net is None:  # 색인할 때만 torch를 띄운다
            self._load_net()
        size, out = int(_env("EMBED_BATCH", "32")), [None] * len(texts)
        order = sorted(range(len(texts)), key=lambda i: -len(texts[i]))  # 길이가 비슷한 글끼리 묶어 빈칸 계산을 줄인다
        for s in range(0, len(order), size):
            ids = order[s:s + size]
            toks = [self._ids(texts[i]) for i in ids]
            n = max(map(len, toks))
            x = torch.tensor([t + [1] * (n - len(t)) for t in toks], device=self._net.device)
            mask = (x != 1).long()
            with torch.inference_mode():
                h = self._net(input_ids=x, attention_mask=mask).last_hidden_state
                m = mask.unsqueeze(-1).to(h.dtype)
                vecs = torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=1).tolist()
            for i, v in zip(ids, vecs):
                out[i] = v
        return out

    @property
    def enabled(self) -> bool:
        return self.provider != "off"

    def ask(self, q: str) -> Future | None:
        """질문 1개를 맡기고 바로 돌아온다. 묶어 계산하는 모델(e5-small, CPU, EMBED_DIM 비움)이 아니면 None."""
        return self.together(self._ids(f"query: {q}")) if self.together else None

    def embed(self, texts: list[str], kind: str = "passage") -> list[list[float]]:
        """kind: query(검색어) | passage(영상 정보). 질문·문서를 나눠 넣는 모델(jina v4 등)에 쓴다."""
        return [self._cut(v) for v in self._embed(texts, kind)]

    def _cut(self, v: list[float]) -> list[float]:
        if not self.dim or len(v) <= self.dim:
            return v
        v = v[:self.dim]
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def _embed(self, texts: list[str], kind: str) -> list[list[float]]:
        if self.provider == "api":
            out: list[list[float]] = []
            for i in range(0, len(texts), 64):  # 한 번에 너무 많이 보내지 않는다
                r = httpx.post(f"{self.base}/embeddings", headers={"Authorization": f"Bearer {self.key}"},
                               json={"model": self.model, "input": texts[i:i + 64]}, timeout=60)
                r.raise_for_status()
                out += [d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"])]
            return out
        if self.provider == "local":
            extra = {}
            if "jina-embeddings-v4" in self.model:
                task = _env("EMBED_TASK", "retrieval")  # 질문·영상 정보를 나눠 넣는 카드 권장 방식
                extra = {"task": task, "prompt_name": kind} if task == "retrieval" else {"task": task}
            if self._e5:
                texts = [f"{kind}: {t}" for t in texts]  # e5 계열은 "query: "/"passage: " 머리말이 필요
                if self._st is None:
                    return self._encode_e5(texts)
            out = self._st.encode(texts, normalize_embeddings=True, batch_size=int(_env("EMBED_BATCH", "32")), **extra).tolist()
            if self._st.device.type == "mps":
                import torch
                torch.mps.empty_cache()  # 큰 모델이 맥 GPU 메모리를 계속 쥐고 있다가 스왑으로 넘치는 것을 막는다
            return out
        raise RuntimeError("임베딩이 꺼져 있어요")


class Reranker:
    def __init__(self):
        self.provider = _env("RERANK_PROVIDER", "off")
        self.model = _env("RERANK_MODEL")
        self.name = f"{self.provider}:{self.model}" if self.provider != "off" else "off"
        if self.provider == "api":
            self.base = _env("RERANK_BASE_URL").rstrip("/")
            self.key = _env("RERANK_API_KEY")
            if not (self.base and self.key and self.model):
                raise RuntimeError("RERANK_BASE_URL, RERANK_API_KEY, RERANK_MODEL을 정해 주세요")
        elif self.provider == "local":
            self.model = self.model or "BAAI/bge-reranker-v2-m3"
            self._ce = None  # 처음 리랭크할 때 불러온다: 기본 검색은 리랭커를 안 써서 메모리를 아낀다 (해결방안 P7)
            self._ce_lock = threading.Lock()
        elif self.provider != "off":
            raise RuntimeError(f"모르는 RERANK_PROVIDER: {self.provider}")

    @property
    def enabled(self) -> bool:
        return self.provider != "off"

    def scores(self, query: str, docs: list[str]) -> list[float]:
        """docs와 같은 순서의 관련도 점수."""
        if self.provider == "api":
            r = httpx.post(f"{self.base}/rerank", headers={"Authorization": f"Bearer {self.key}"},
                           json={"model": self.model, "query": query, "documents": docs, "top_n": len(docs)}, timeout=60)
            r.raise_for_status()
            out = [0.0] * len(docs)
            for item in r.json()["results"]:
                out[item["index"]] = float(item.get("relevance_score", item.get("score", 0.0)))
            return out
        if self.provider == "local":
            with self._ce_lock:
                if self._ce is None:
                    self._ce = _local_import("리랭커").CrossEncoder(self.model, trust_remote_code=True, device=_device())
            return [float(s) for s in self._ce.predict([(query, d) for d in docs])]
        raise RuntimeError("리랭커가 꺼져 있어요")


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    return Embedder()


@lru_cache(maxsize=1)
def get_reranker() -> Reranker:
    return Reranker()
