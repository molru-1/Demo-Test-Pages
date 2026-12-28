/* file-warn.ts에서 만든 파일. 직접 고치지 않는다 */ // 파일을 바로 열면 다른 코드가 돌지 않아서, 그때만 안내를 남긴다
if (location.protocol !== 'file:') document.getElementById('file-warn') .hidden = true;
