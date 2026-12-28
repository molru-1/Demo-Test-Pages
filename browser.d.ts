// 브라우저에는 있는데 TypeScript에는 타입이 없는 것. 화면 코드가 모두 같이 쓴다.
interface SpeechRecognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  processLocally: boolean;
  onresult: (event: SpeechRecognitionEvent) => void;
  onerror: (event: SpeechRecognitionErrorEvent) => void;
  onend: () => void;
  start(track?: MediaStreamTrack): void;
  stop(): void;
  abort(): void;
}
interface SpeechRecognitionClass {
  prototype: SpeechRecognition;
  new (): SpeechRecognition;
  available?(options: { langs: string[]; processLocally: boolean }): Promise<string>;
  install?(options: { langs: string[]; processLocally: boolean }): Promise<boolean>;
}
interface Window {
  SpeechRecognition?: SpeechRecognitionClass;
  webkitSpeechRecognition?: SpeechRecognitionClass;
  webkitAudioContext?: typeof AudioContext;
}
interface Navigator { deviceMemory?: number }

// 주소로 바로 불러오는 라이브러리(transformers.js, Anthropic SDK). 쓰는 쪽에서 필요한 타입만 적는다.
declare module 'https://*';
