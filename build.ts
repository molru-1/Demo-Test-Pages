// 브라우저는 TypeScript를 읽지 못한다. 그래서 화면이 부르는 .js를 .ts에서 만든다. 고칠 때는 .ts를 고치고 이 파일을 돌린다.
//   node build.ts                         화면용 .js
//   node build.ts <diagram-atlas 폴더>    화면용 .js와 구성도 HTML
// Node 22.18 이상이면 되고 설치할 것은 없다. 타입을 지우기만 하고, 타입이 맞는지는 보지 않는다.
import { execFileSync } from 'node:child_process';
import { globSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

const atlas = process.argv[2] && resolve(process.argv[2]);
process.chdir(import.meta.dirname);

// 지운 자리는 빈칸으로 남아서 .ts와 줄 번호가 같다
const strip = (file: string) => stripTypeScriptTypes(readFileSync(file, 'utf8'));
const pages = globSync('{.,stt-lite,voice-search*}/*.ts').filter(f => f !== 'build.ts' && !f.endsWith('.d.ts'));
for (const f of pages) writeFileSync(f.replace(/ts$/, 'js'), `/* ${f}에서 만든 파일. 직접 고치지 않는다 */ ${strip(f)}`);
console.log(`화면용 .js ${pages.length}개를 만들었다`);

if (atlas) for (const first of globSync('{stt-lite,voice-search*/docs}/*/00-atlas.ts')) {
  const source = dirname(first), temp = mkdtempSync(join(tmpdir(), 'atlas-'));
  for (const f of globSync('*.ts', { cwd: source })) writeFileSync(join(temp, f.replace(/ts$/, 'js')), strip(join(source, f)));
  execFileSync(process.execPath, [join(atlas, 'scripts/build.mjs'), temp, '-o', source.slice(0, source.lastIndexOf('_')) + '.html'], { stdio: 'inherit' });
  rmSync(temp, { recursive: true });
}
