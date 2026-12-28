// 마이크로 한 번 듣고 글자로 바꾼다.
// 이렇게 만든 이유와 측정값: https://github.com/molru-1/Demo-Test-Pages/tree/main/stt-lite

export interface Heard {
  text: string
  error: string // 잘 들었으면 빈 글자, 아니면 'NotAllowedError', 'no-speech' 같은 브라우저의 오류 이름
}

// TypeScript에 SpeechRecognition의 타입이 없어서 여기서 쓰는 것만 적는다
interface Recognizer {
  onresult: (event: SpeechRecognitionEvent) => void
  onerror: (event: SpeechRecognitionErrorEvent) => void
  onend: () => void
  start(track: MediaStreamTrack): void
  stop(): void
  abort(): void
}
type Name = 'SpeechRecognition' | 'webkitSpeechRecognition'
const browser = window as unknown as Partial<Record<Name, new () => Recognizer>>
const SR = browser.SpeechRecognition ?? browser.webkitSpeechRecognition

// 증폭은 브라우저의 자동 음량에 맡긴다. 잡음 제거는 켜면 더 틀려서 끈다. 마이크 창이 열려 있으면 영상이 멈춰서 에코 제거도 끈다.
const MIC = { audio: { autoGainControl: true, noiseSuppression: false, echoCancellation: false } }

// 문장이 끝나는 말. 이어 듣기는 이 말로 끝나면 0.7초, 아니면 1.5초 동안 새 글자가 없을 때 끝낸다.
const END = /(줘|주세요|돼요?|있어|없어|뭐야|나요|까요?|재생|멈춰|그만|도움말|앞으로|뒤로|켜기|끄기)$/

// 후보 3개 가운데 명령과 딱 맞는 것이 있으면 1순위 대신 쓴다. 없으면 1순위를 그대로 둔다.
const COMMAND = /^(재생|멈춰|도움말|볼륨 ?(올려|내려) ?줘|\d+ ?초 ?(앞|뒤)으?로|((화면|음성|영상) ?)?(해설|자막) ?(켜 ?줘|꺼 ?줘|켜기|끄기|틀어 ?줘|보여 ?줘|숨겨 ?줘|그만))$/
const MISHEARD: [RegExp, string][] = [
  [/거죠$/, '꺼 줘'],
  [/^차 ?막혀 ?줘$/, '자막 켜 줘'],
  [/해솔/, '해설'],
  [/^식초 ?(?=앞|뒤)/, '10초 '],
]
function pick(alts: string[]) {
  const fixed = alts.map((alt) => MISHEARD.reduce((text, [from, to]) => text.replace(from, to), alt.trim()))
  return fixed.find((text) => COMMAND.test(text)) ?? alts[0].trim()
}

// 인식기 하나를 돌린다. continuous=false는 말이 멎으면 브라우저가 끝내고, true는 새 글자가 없을 때 여기서 끝낸다.
function recognize(track: MediaStreamTrack, continuous: boolean, onText: (text: string) => void = () => {}) {
  if (!SR) throw new DOMException('음성 인식이 없는 브라우저', 'NotSupportedError')
  const rec = new SR()
  let wait: ReturnType<typeof setTimeout> | undefined
  let limit: ReturnType<typeof setTimeout> | undefined
  let alts: string[] | null = null
  let text = ''
  let error = ''
  Object.assign(rec, { lang: 'ko-KR', interimResults: true, maxAlternatives: 3, continuous })
  const done = new Promise<Heard>((resolve) => {
    rec.onend = () => {
      clearTimeout(wait)
      clearTimeout(limit)
      resolve({ text: alts ? pick(alts) : text, error }) // 확정 결과가 안 오면 마지막 중간 글자를 쓴다
    }
  })
  rec.onerror = (event) => { error = event.error }
  rec.onresult = (event) => {
    const results = [...event.results]
    const now = results.map((result) => result[0].transcript).join('').trim()
    alts = results.length === 1 && results[0].isFinal ? [...results[0]].map((alt) => alt.transcript) : null
    if (now.replaceAll(' ', '') === text.replaceAll(' ', '')) return
    text = now
    onText(text)
    if (continuous) {
      clearTimeout(wait)
      wait = setTimeout(() => rec.stop(), END.test(text) ? 700 : 1500)
    }
  }
  rec.start(track)
  // 주변 말소리 때문에 글자가 계속 늘어도 15초면 끝낸다.
  // iOS 27은 끝났다는 신호가 안 올 때가 있어 2초 더 기다리고 직접 끝낸다(WebKit 버그 321436).
  limit = setTimeout(() => {
    rec.stop()
    setTimeout(rec.onend, 2000)
  }, 15000)
  return { done, heard: () => text, stop: () => rec.stop(), abort: () => rec.abort() }
}

// 한 번 듣는다. onStart는 마이크가 열려 말해도 될 때, onText는 들은 글자가 바뀔 때마다 부른다.
export function listen({ onText, onStart = () => {} }: { onText?: (text: string) => void; onStart?: () => void } = {}) {
  let running: ReturnType<typeof recognize>[] = []
  let stream: MediaStream | undefined
  let stopped = false

  async function hear(): Promise<Heard> {
    // 마이크를 골라 넣을 수 없는 브라우저(Safari, 안드로이드)는 {}를 무시하고 기본 마이크로 바로 듣는다. 나머지는 TypeError를 낸다.
    try {
      running = [recognize({} as MediaStreamTrack, false, onText)]
    } catch (error) {
      if (!(error instanceof TypeError)) throw error
    }
    if (running[0]) {
      onStart()
      return running[0].done
    }

    stream = await navigator.mediaDevices.getUserMedia(MIC)
    if (stopped) return { text: '', error: 'aborted' }
    const track = stream.getAudioTracks()[0]
    const one = recognize(track, false)
    const long = recognize(track, true, onText)
    running = [one, long]
    onStart()
    // 한 문장 인식이 먼저 끝난다. 문장이 끝난 말이면 바로 쓰고, 말하다 멈춘 것이면 이어 듣기를 기다린다.
    const first = one.done.then((result) => (END.test(result.text) || (result.text && !long.heard()) ? result : long.done))
    // 둘 다 들은 글자가 없으면 3초만 더 듣는다. 소리는 났는데 인식기가 글자를 못 낼 때 15초를 기다리지 않게.
    one.done.then(() => setTimeout(() => long.heard() || long.stop(), 3000))
    let result = await Promise.race([first, long.done])
    if (!result.text) result = await one.done
    one.abort()
    long.abort()
    return result
  }

  const done: Promise<Heard> = hear()
    .catch((error) => ({ text: '', error: error.name }))
    .finally(() => stream?.getTracks().forEach((track) => track.stop()))
  function stop() {
    stopped = true
    running.forEach((recognizer) => recognizer.stop())
  }
  return { done, stop }
}
