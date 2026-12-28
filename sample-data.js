/* sample-data.ts에서 만든 파일. 직접 고치지 않는다 */ // 가짜 데이터, 혜성(영상 정보)·건호(해설)·정혁(자막) 결과물 받으면 교체
// 검색·RAG 테스트용으로 지어낸 영상 6개와 세그먼트, 평가 질문이에요.
//
// 형식 (JSON 파일로 바꿔 넣을 때도 같아요)
                                                                    
                          
             
                   
                      
                                                              
                   
               
 
                        
            
                                                  
                                                  
                                           
                                   
                 
                      
 
                                                                                      

export const SAMPLE             = {
  videos: [
    { id: 'v1', title: '예시 드라마 21회', genre: '드라마' },
    { id: 'v2', title: '예시 드라마 20회', genre: '드라마' },
    { id: 'v3', title: '예시 다큐 1화', genre: '다큐' },
    { id: 'v4', title: '예시 뉴스 12월 18일', genre: '뉴스' },
    { id: 'v5', title: '예시 교육 3강', genre: '교육' },
    { id: 'v6', title: '예시 음악 공연', genre: '음악' },
  ],
  segments: [
    { id: 'v1-meta', video_id: 'v1', start: 0, kind: 'meta', text: '예시 드라마 21회. 민수와 지은이 오래된 저택의 비밀을 파헤치는 미스터리 드라마.' },
    { id: 'v1-s1', video_id: 'v1', start: 12, kind: 'description', text: '어두운 복도, 민수가 손전등을 들고 문 쪽을 돌아봅니다.' },
    { id: 'v1-s2', video_id: 'v1', start: 12.5, kind: 'sfx', text: '[쿵!] 문이 세게 닫히는 소리' },
    { id: 'v1-s3', video_id: 'v1', start: 13, kind: 'dialogue', speaker: '민수', text: '거기 누구야?' },
    { id: 'v1-s4', video_id: 'v1', start: 15, kind: 'music', text: '[♪ 긴장되는 음악]' },
    { id: 'v1-s5', video_id: 'v1', start: 310, kind: 'dialogue', speaker: '지은', text: '이 열쇠, 할머니 방에서 찾았어.' },
    { id: 'v1-s6', video_id: 'v1', start: 312, kind: 'description', text: '지은이 녹슨 열쇠를 민수에게 건넵니다.' },
    { id: 'v1-s7', video_id: 'v1', start: 1500, kind: 'description', text: '민수가 계단에 주저앉아 눈물을 흘립니다.' },
    { id: 'v1-s8', video_id: 'v1', start: 1502, kind: 'dialogue', speaker: '민수', text: '형이 살아 있었다니, 왜 말 안 했어.' },
    { id: 'v1-s9', video_id: 'v1', start: 2800, kind: 'description', text: '비 오는 밤, 두 사람이 우산 하나를 나눠 쓰고 걷습니다.' },

    { id: 'v2-meta', video_id: 'v2', start: 0, kind: 'meta', text: '예시 드라마 20회. 민수가 저택으로 이사 온 첫날 이야기.' },
    { id: 'v2-s1', video_id: 'v2', start: 60, kind: 'description', text: '이삿짐 트럭이 언덕 위 저택 앞에 멈춥니다.' },
    { id: 'v2-s2', video_id: 'v2', start: 62, kind: 'dialogue', speaker: '민수', text: '여기가 이제 우리 집이야?' },
    { id: 'v2-s3', video_id: 'v2', start: 900, kind: 'sfx', text: '[유리 깨지는 소리]' },
    { id: 'v2-s4', video_id: 'v2', start: 902, kind: 'description', text: '지은이 깨진 창문을 보고 놀라 뒷걸음질 칩니다.' },
    { id: 'v2-s5', video_id: 'v2', start: 1800, kind: 'dialogue', speaker: '지은', text: '밤에는 지하실에 절대 내려가지 마.' },

    { id: 'v3-meta', video_id: 'v3', start: 0, kind: 'meta', text: '예시 다큐 1화. 동해 바다 생물의 사계절을 담은 자연 다큐멘터리.' },
    { id: 'v3-s1', video_id: 'v3', start: 30, kind: 'description', text: '푸른 바다 위로 혹등고래가 꼬리를 높이 들어 올립니다.' },
    { id: 'v3-s2', video_id: 'v3', start: 32, kind: 'dialogue', speaker: '내레이터', text: '혹등고래는 매년 겨울 따뜻한 바다로 떠납니다.' },
    { id: 'v3-s3', video_id: 'v3', start: 400, kind: 'description', text: '해녀가 물속에서 전복을 따서 망태기에 담습니다.' },
    { id: 'v3-s4', video_id: 'v3', start: 402, kind: 'sfx', text: '[숨비소리]' },
    { id: 'v3-s5', video_id: 'v3', start: 1200, kind: 'description', text: '해파리 떼가 어두운 바닷속에서 빛을 냅니다.' },
    { id: 'v3-s6', video_id: 'v3', start: 1201, kind: 'music', text: '[♪ 잔잔한 피아노]' },

    { id: 'v4-meta', video_id: 'v4', start: 0, kind: 'meta', text: '예시 뉴스 12월 18일. 오늘의 주요 뉴스.' },
    { id: 'v4-s1', video_id: 'v4', start: 5, kind: 'dialogue', speaker: '앵커', text: '첫 소식입니다. 오늘 서울에 올겨울 첫 대설주의보가 내려졌습니다.' },
    { id: 'v4-s2', video_id: 'v4', start: 40, kind: 'description', text: '눈 덮인 도로에서 차들이 천천히 움직입니다.' },
    { id: 'v4-s3', video_id: 'v4', start: 300, kind: 'dialogue', speaker: '앵커', text: '다음은 경제 소식입니다. 기준금리가 동결됐습니다.' },
    { id: 'v4-s4', video_id: 'v4', start: 600, kind: 'dialogue', speaker: '기자', text: '시각장애인을 위한 음성 안내 키오스크가 시범 설치됐습니다.' },

    { id: 'v5-meta', video_id: 'v5', start: 0, kind: 'meta', text: '예시 교육 3강. 파이썬 반복문 for와 while 기초 강의.' },
    { id: 'v5-s1', video_id: 'v5', start: 20, kind: 'dialogue', speaker: '강사', text: '오늘은 for 문으로 리스트를 하나씩 꺼내는 방법을 배워요.' },
    { id: 'v5-s2', video_id: 'v5', start: 400, kind: 'description', text: '화면에 for i in range(5) 코드가 나옵니다.' },
    { id: 'v5-s3', video_id: 'v5', start: 900, kind: 'dialogue', speaker: '강사', text: 'while 문은 조건이 참인 동안 계속 반복합니다.' },
    { id: 'v5-s4', video_id: 'v5', start: 1300, kind: 'dialogue', speaker: '강사', text: '무한 반복에 빠지면 Ctrl+C로 멈추세요.' },

    { id: 'v6-meta', video_id: 'v6', start: 0, kind: 'meta', text: '예시 음악 공연. 현악 사중주 연말 콘서트 실황.' },
    { id: 'v6-s1', video_id: 'v6', start: 10, kind: 'sfx', text: '[박수 소리]' },
    { id: 'v6-s2', video_id: 'v6', start: 12, kind: 'description', text: '연주자 네 명이 무대에 올라 관객에게 인사합니다.' },
    { id: 'v6-s3', video_id: 'v6', start: 15, kind: 'music', text: '[♪ 바이올린 독주]' },
    { id: 'v6-s4', video_id: 'v6', start: 1500, kind: 'description', text: '첼로 연주자가 눈을 감고 활을 천천히 움직입니다.' },
    { id: 'v6-s5', video_id: 'v6', start: 2400, kind: 'sfx', text: '[환호와 기립 박수]' },
  ],
  queries: [
    { q: '예시 드라마 21회', type: 'title', video: 'v1' },
    { q: '드라마 21회 틀어줘', type: 'title', video: 'v1' },
    { q: '예시 드라마 이십일회', type: 'title', video: 'v1' },
    { q: '바다 다큐', type: 'title', video: 'v3' },
    { q: '오늘 뉴스', type: 'title', video: 'v4' },
    { q: '파이썬 강의', type: 'title', video: 'v5' },
    { q: '현악 사중주 공연', type: 'title', video: 'v6' },
    { q: '민수가 우는 장면', type: 'scene', segments: ['v1-s7', 'v1-s8'] },
    { q: '문 쾅 닫히는 장면', type: 'scene', segments: ['v1-s2'] },
    { q: '열쇠 건네주는 장면', type: 'scene', segments: ['v1-s5', 'v1-s6'] },
    { q: '고래 나오는 장면', type: 'scene', segments: ['v3-s1', 'v3-s2'] },
    { q: '해녀가 전복 따는 장면', type: 'scene', segments: ['v3-s3', 'v3-s4'] },
    { q: '창문 깨지는 장면', type: 'scene', segments: ['v2-s3', 'v2-s4'] },
    { q: '지하실 가지 말라고 한 장면', type: 'scene', segments: ['v2-s5'] },
    { q: '눈 많이 온다는 뉴스', type: 'scene', segments: ['v4-s1', 'v4-s2'] },
    { q: '금리 관련 뉴스', type: 'scene', segments: ['v4-s3'] },
    { q: 'while 문 설명하는 부분', type: 'scene', segments: ['v5-s3'] },
    { q: '무한 반복 멈추는 방법', type: 'scene', segments: ['v5-s4'] },
    { q: '관객들이 박수치는 장면', type: 'scene', segments: ['v6-s1', 'v6-s5'] },
    { q: '이사 오는 장면', type: 'scene', segments: ['v2-s1', 'v2-s2'] },
    { q: '빗속을 같이 걷는 장면', type: 'scene', segments: ['v1-s9'] },
    { q: '축구 경기 하이라이트', type: 'none' },
    { q: '김치찌개 끓이는 법 알려줘', type: 'none' },
  ],
};
