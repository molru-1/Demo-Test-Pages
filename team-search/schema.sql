-- 검색에 쓰는 영상 벡터. 영상 글이 바뀌면 text_hash가 달라져서 다시 계산해요.
-- 표를 만드는 순서와 상관없게 videos와 연결하지 않아요.
CREATE TABLE IF NOT EXISTS search_vectors (
    video_id  text PRIMARY KEY,
    text_hash text NOT NULL,
    vector    bytea NOT NULL -- 4바이트 실수 384개
);
