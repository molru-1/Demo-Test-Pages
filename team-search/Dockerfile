FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# 검색 모델(MIT, 476MB). 저장소에 넣기에는 커서 이미지를 만들 때 받아요.
ARG MODEL=https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3
ADD --chmod=755 --checksum=sha256:1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477 $MODEL/model.safetensors model/
ADD --chmod=755 --checksum=sha256:cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865 $MODEL/sentencepiece.bpe.model model/
COPY src ./src
# 계산에 코어를 하나만 써요. 여러 개를 쓰면 서로 기다려서 느려져요.
ENV OPENBLAS_NUM_THREADS=1
USER nobody
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
