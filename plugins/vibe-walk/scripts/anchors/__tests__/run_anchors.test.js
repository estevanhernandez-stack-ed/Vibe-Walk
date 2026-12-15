'use strict';
// run_anchors.js against real files: every stop is anchored, already anchored,
// or in REVIEW_NEEDED.md. None may go missing.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { run } = require('../run_anchors.js');

const SCRIPTS = path.resolve(__dirname, '..');
let app;

const COMPONENT = "export function Side() {\n  return <nav className=\"s\">x</nav>;\n}\n";
const FRAGMENT = 'export function Frag() {\n  return <><h1>a</h1><p>b</p></>;\n}\n';

beforeEach(() => {
  app = fs.mkdtempSync(path.join(os.tmpdir(), 'vibe-walk-'));
  fs.mkdirSync(path.join(app, 'src'));
});
afterEach(() => fs.rmSync(app, { recursive: true, force: true }));

const write = (name, text) => fs.writeFileSync(path.join(app, 'src', name), text);
const read = (name) => fs.readFileSync(path.join(app, 'src', name), 'utf8');
const reviewFile = () => path.join(app, 'REVIEW_NEEDED.md');

function plan(stops, extra = {}) {
  const file = path.join(app, 'build-plan.json');
  fs.writeFileSync(file, JSON.stringify({ app_path: app, tour_stops: stops, ...extra }));
  return file;
}
function go(stops, extra) {
  const lines = [];
  const code = run(plan(stops, extra), { stdout: (l) => lines.push(l), stderr: (l) => lines.push(l) });
  return { code, text: lines.join('\n') };
}
const stop = (anchor, file) => ({ name: anchor, anchor, file: `src/${file}` });

test('a clean component is anchored and the pass reports clean', () => {
  write('Side.tsx', COMPONENT);
  expect(go([stop('side', 'Side.tsx')]).code).toBe(0);
  expect(read('Side.tsx')).toContain('data-tour="side"');
  expect(fs.existsSync(reviewFile())).toBe(false);
});

test.each([
  ['a fragment root', FRAGMENT, 'FRAGMENT_ROOT'],
  ['a class component', 'export class A extends React.Component { render() { return <p>x</p>; } }\n', 'UNKNOWN'],
  ['a file that does not parse', 'export function (((\n', 'UNKNOWN'],
])('%s halts for review and the file is unchanged', (_, source, code) => {
  write('X.tsx', source);
  expect(go([stop('x', 'X.tsx')]).code).toBe(3);
  expect(read('X.tsx')).toBe(source);
  expect(fs.readFileSync(reviewFile(), 'utf8')).toContain(`\`${code}\``);
});

describe('a file with more than one component', () => {
  const BADGE = 'const Badge = () => (<i>b</i>);\n';
  const SHELL = 'const DashboardShell: React.FC = () => {\n  const onClick = () => { return 1; };\n  return <main onClick={onClick}>x</main>;\n};\nexport default DashboardShell;\n';

  test('the component the stop names is anchored, not the first one', () => {
    write('DashboardShell.tsx', BADGE + SHELL);
    const named = { name: 'DashboardShell', anchor: 'dashboard-shell', file: 'src/DashboardShell.tsx' };
    expect(go([named]).code).toBe(0);
    expect(read('DashboardShell.tsx')).toMatch(/<main\s+data-tour="dashboard-shell"/);
    expect(read('DashboardShell.tsx')).toContain('<i>b</i>');
  });

  test.each([
    ['the named one is wrapped in memo', `${BADGE}const Panel = memo(() => <p>x</p>);\n`, 'HOC_WRAPPED'],
    ['the named one is a class', `${BADGE}class Panel extends React.Component { render() { return <p>x</p>; } }\n`, 'UNKNOWN'],
    ['the main one is an anonymous default export', `${BADGE}export default () => <main>hi</main>;\n`, 'AMBIGUOUS_COMPONENT'],
    ['none has the stop name', `${BADGE}const Other = () => (<p>x</p>);\n`, 'AMBIGUOUS_COMPONENT'],
  ])('%s: review, file unchanged', (_, source, code) => {
    write('Panel.tsx', source);
    expect(go([{ name: 'Panel', anchor: 'panel', file: 'src/Panel.tsx' }]).code).toBe(3);
    expect(read('Panel.tsx')).toBe(source);
    expect(fs.readFileSync(reviewFile(), 'utf8')).toContain(`\`${code}\``);
  });

  test('a lower-case helper does not count as a component', () => {
    write('page.tsx', 'function format(x) {\n  return x + 1;\n}\nexport default function Home() {\n  return <main>x</main>;\n}\n');
    expect(go([stop('landing', 'page.tsx')]).code).toBe(0);
    expect(read('page.tsx')).toContain('<main data-tour="landing">');
  });
});

test('a missing file and a file outside the app go to review', () => {
  const result = go([stop('gone', 'Gone.tsx'), { name: 'out', anchor: 'out', file: '../out.tsx' }]);
  expect(result.code).toBe(3);
  expect(result.text).toContain('review needed: 2 of 2');
});

test('an anonymous default export on its own is anchored', () => {
  write('page.tsx', 'export default () => <main>hi</main>;\n');
  expect(go([stop('landing', 'page.tsx')]).code).toBe(0);
  expect(read('page.tsx')).toContain('<main data-tour="landing">');
});

test('a second run passes, and does not touch the file again', () => {
  write('Side.tsx', COMPONENT);
  go([stop('side', 'Side.tsx')]);
  const once = read('Side.tsx');
  const again = go([stop('side', 'Side.tsx')]);
  expect(again.code).toBe(0);
  expect(again.text).toContain('present');
  expect(read('Side.tsx')).toBe(once);
});

test('an anchor added by hand clears the review and its file', () => {
  write('Frag.tsx', FRAGMENT);
  expect(go([stop('frag', 'Frag.tsx')]).code).toBe(3);
  write('Frag.tsx', FRAGMENT.replace('<h1>', '<h1 data-tour="frag">'));
  expect(go([stop('frag', 'Frag.tsx')]).code).toBe(0);
  expect(fs.existsSync(reviewFile())).toBe(false);
});

test('a REVIEW_NEEDED.md the plugin did not write is kept', () => {
  write('Side.tsx', COMPONENT);
  fs.writeFileSync(reviewFile(), '# mine\n');
  expect(go([stop('side', 'Side.tsx')]).code).toBe(0);
  expect(fs.readFileSync(reviewFile(), 'utf8')).toBe('# mine\n');
});

test('an element anchored under another name goes to review', () => {
  write('Side.tsx', COMPONENT.replace('<nav', '<nav data-tour="old"'));
  expect(go([stop('side', 'Side.tsx')]).code).toBe(3);
  expect(fs.readFileSync(reviewFile(), 'utf8')).toContain('ALREADY_ANCHORED');
});

test.each([
  ['LF', (s) => s],
  ['CRLF', (s) => s.replace(/\n/g, '\r\n')],
  ['tab-indented', (s) => s.replace(/ {2}/g, '\t')],
])('only the attribute is added: %s file', (_, shape) => {
  const source = shape(
    "export function Side() {\n  return (\n    <nav\n      className='s'>\n        {a  &&  <b>é</b>}\n    <i/></nav>\n  )\n}\n",
  );
  write('Side.tsx', source);
  expect(go([stop('side', 'Side.tsx')]).code).toBe(0);
  expect(read('Side.tsx')).toBe(source.replace('<nav', '<nav data-tour="side"'));
});

test('the attribute goes after a type argument', () => {
  write('Pick.tsx', "import { Select } from './s';\nexport const Pick = () => <Select<string> a=\"1\" />;\n");
  expect(go([stop('pick', 'Pick.tsx')]).code).toBe(0);
  expect(read('Pick.tsx')).toContain('<Select<string> data-tour="pick" a="1" />');
});

test.each(['ThemeProvider', 'ErrorBoundary', 'Suspense'])('a %s root goes to review: it renders no element', (tag) => {
  const source = `import { ${tag} } from './x';\nexport const App = () => <${tag}><main/></${tag}>;\n`;
  write('App.tsx', source);
  expect(go([stop('app', 'App.tsx')]).code).toBe(3);
  expect(read('App.tsx')).toBe(source);
  expect(fs.readFileSync(reviewFile(), 'utf8')).toContain('THIRD_PARTY_COMPONENT');
});

test('an anchor that is not kebab-case is refused', () => {
  write('Side.tsx', COMPONENT);
  expect(go([stop('a" onClick="x', 'Side.tsx')]).code).toBe(3);
  expect(read('Side.tsx')).toBe(COMPONENT);
});

test('a plan without tour_stops or with a relative app_path is refused', () => {
  expect(go([]).code).toBe(1);
  expect(go([stop('side', 'Side.tsx')], { app_path: 'app' }).code).toBe(1);
});

describe('from an installed copy, with no node_modules above it', () => {
  const runCopy = () => {
    const plugin = path.join(app, 'plugin');
    fs.mkdirSync(plugin);
    for (const f of ['run_anchors.js', 'inject_anchors.js']) fs.copyFileSync(path.join(SCRIPTS, f), path.join(plugin, f));
    const file = plan([stop('side', 'Side.tsx')]);
    return spawnSync(process.execPath, [path.join(plugin, 'run_anchors.js'), file], { cwd: os.tmpdir(), encoding: 'utf8' });
  };

  test('without jscodeshift it says what to install and changes nothing', () => {
    write('Side.tsx', COMPONENT);
    const done = runCopy();
    expect(done.status).toBe(2);
    expect(done.stderr).toContain('npm install --save-dev jscodeshift');
    expect(read('Side.tsx')).toBe(COMPONENT);
  });

  test("it uses the app's own jscodeshift", () => {
    write('Side.tsx', COMPONENT);
    const real = path.dirname(require.resolve('jscodeshift/package.json'));
    fs.mkdirSync(path.join(app, 'node_modules'));
    fs.symlinkSync(real, path.join(app, 'node_modules', 'jscodeshift'), 'junction');
    const done = runCopy();
    expect(done.stderr).toBe('');
    expect(done.status).toBe(0);
    expect(read('Side.tsx')).toContain('data-tour="side"');
  });
});
