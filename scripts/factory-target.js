// Targets de la factory: verify, integration_check y build (arquitectura, "Cómo se verifica").
// Uso: node scripts/factory-target.js <verify|integration_check|build>
// verify e integration_check no usan red (solo 127.0.0.1) y fuerzan el proveedor `fake`.
'use strict';

const { spawn, spawnSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const TARGETS = ['verify', 'integration_check', 'build'];
const EXIT_CONFIG = 2;
// Archivos que el escáner de secretos no revisa: hashes del lock, la propia línea base y
// los agentes generados por la factory (contienen hashes hexadecimales de sellado).
const SECRET_SCAN_EXCLUDE = [/^uv\.lock$/, /^\.secrets\.baseline$/, /^\.claude\//];

function baseEnv(extra = {}) {
  const env = { ...process.env, PYTHONIOENCODING: 'utf-8', BAP_MODEL_PROVIDER: 'fake', ...extra };
  delete env.OPENAI_API_KEY;
  delete env.LOGFIRE_TOKEN;
  return env;
}

function run(label, command, args, options = {}) {
  console.log(`==> ${label}: ${command} ${args.length > 8 ? `${args.slice(0, 4).join(' ')} ...` : args.join(' ')}`);
  const result = spawnSync(command, args, {
    cwd: ROOT,
    stdio: 'inherit',
    env: baseEnv(options.env),
    ...options.spawn,
  });
  if (result.error) {
    console.error(`No se pudo ejecutar ${command}: ${result.error.message}`);
    return EXIT_CONFIG;
  }
  return result.status ?? 1;
}

function trackedFilesForSecretScan() {
  const listing = spawnSync('git', ['ls-files'], { cwd: ROOT, encoding: 'utf8' });
  if (listing.status !== 0) {
    console.error('git ls-files falló');
    return null;
  }
  return listing.stdout
    .split(/\r?\n/)
    .filter((file) => file && fs.existsSync(path.join(ROOT, file)))
    .filter((file) => !SECRET_SCAN_EXCLUDE.some((pattern) => pattern.test(file)));
}

function verify() {
  const files = trackedFilesForSecretScan();
  if (files === null) return 1;
  const steps = [
    ['sync', 'uv', ['sync', '--frozen']],
    ['formato', 'uv', ['run', 'ruff', 'format', '--check', '.']],
    ['estilo y seguridad (S)', 'uv', ['run', 'ruff', 'check', '.']],
    ['tipos', 'uv', ['run', 'mypy']],
    ['capas (import-linter)', 'uv', ['run', 'lint-imports']],
    ['secretos', 'uv', ['run', 'detect-secrets-hook', '--baseline', '.secrets.baseline', ...files]],
    ['pruebas', 'uv', ['run', 'pytest', '--cov=bank_agent', '--cov-fail-under=90', '-q']],
    ['evaluación F3 (fake)', 'uv', ['run', 'python', '-m', 'evals.f3', '--provider', 'fake']],
  ];
  for (const [label, command, args] of steps) {
    const code = run(label, command, args);
    if (code !== 0) return code;
  }
  const report = path.join(ROOT, 'var', 'evals', 'f3-fake.json');
  if (!fs.existsSync(report)) {
    console.error('La evaluación F3 no generó var/evals/f3-fake.json');
    return 1;
  }
  return 0;
}

function build() {
  const steps = [
    ['lock', 'uv', ['lock', '--check']],
    ['paquete', 'uv', ['build']],
    ['auditoría de dependencias', 'uv', ['run', 'pip-audit']],
  ];
  for (const [label, command, args] of steps) {
    const code = run(label, command, args);
    if (code !== 0) return code;
  }
  return 0;
}

async function waitForHealth(port, child, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error(`el servicio terminó antes de responder (código ${child.exitCode})`);
    try {
      const response = await fetch(`http://127.0.0.1:${port}/health`);
      if (response.status === 200) return;
    } catch {
      // aún no escucha
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`el servicio no respondió /health en ${timeoutMs} ms`);
}

function stopTree(child) {
  if (child.exitCode !== null) return;
  if (process.platform === 'win32') {
    spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
  } else {
    child.kill('SIGTERM');
  }
}

function check(condition, message) {
  if (!condition) throw new Error(message);
  console.log(`    ok: ${message}`);
}

async function postQuestion(port, body) {
  const response = await fetch(`http://127.0.0.1:${port}/v1/questions`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  return { status: response.status, json: await response.json() };
}

async function integrationChecks(port) {
  const answered = await postQuestion(port, {
    customer_id: 'cli-001',
    question: '¿Cuánto cuesta el mantenimiento de la cuenta sueldo?',
  });
  check(answered.status === 200 && answered.json.status === 'answered', 'API-1: respuesta answered');
  check(answered.json.answer.includes('8,00'), 'API-1: la respuesta contiene 8,00');
  check(
    answered.json.sources.some((s) => s.document_id === 'comisiones' && s.section === 'Cuenta Sueldo'),
    'API-1: fuente comisiones > Cuenta Sueldo',
  );
  check(/^[0-9a-f]{32}$/.test(answered.json.trace_id), 'API-1: trace_id de 32 hex');

  const none = await postQuestion(port, { customer_id: 'cli-001', question: '¿Tienen seguro de mascotas?' });
  check(none.status === 200 && none.json.status === 'no_information' && none.json.sources.length === 0, 'RAG-6: no_information');

  const scope = await postQuestion(port, { customer_id: 'cli-001', question: '¿Cuál es mi saldo?' });
  check(scope.status === 200 && scope.json.status === 'out_of_scope' && scope.json.sources.length === 0, 'SCP-1: out_of_scope');

  const invalid = await postQuestion(port, { question: 'hola' });
  check(
    invalid.status === 422 &&
      invalid.json.error.code === 'validation_error' &&
      invalid.json.error.details.some((d) => d.field === 'customer_id'),
    'API-2: 422 con detalle customer_id',
  );

  const spec = await (await fetch(`http://127.0.0.1:${port}/openapi.json`)).json();
  check(Boolean(spec.paths['/v1/questions']?.post) && Boolean(spec.paths['/health']), 'API-10: openapi describe /v1/questions y /health');
  const health = await fetch(`http://127.0.0.1:${port}/health`);
  check(health.status === 200, 'API-10: /health responde 200');
}

function startupWithoutKey(indexDir) {
  console.log('==> CFG-1: arranque con openai sin OPENAI_API_KEY');
  const result = spawnSync('uv', ['run', 'bank-agent', 'serve'], {
    cwd: ROOT,
    encoding: 'utf8',
    env: baseEnv({ BAP_MODEL_PROVIDER: 'openai', LOGFIRE_TOKEN: 'tok-prueba-123', BAP_INDEX_DIR: indexDir }),
  });
  check(result.status === 2, 'CFG-1: código de salida 2');
  check(result.stderr.includes('OPENAI_API_KEY'), 'CFG-1: stderr nombra OPENAI_API_KEY');
  check(!result.stderr.includes('tok-prueba-123') && !result.stdout.includes('tok-prueba-123'), 'CFG-1: no imprime el token');
}

async function integrationCheck() {
  const slot = Number.parseInt(process.env.FACTORY_SLOT ?? '0', 10) || 0;
  const port = 18000 + slot;
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bank-agent-check-'));
  const indexDir = path.join(tmp, 'index');
  let server = null;
  let output = '';
  try {
    const indexCode = run('indexar', 'uv', ['run', 'bank-agent', 'index'], { env: { BAP_INDEX_DIR: indexDir } });
    if (indexCode !== 0) return indexCode;

    console.log(`==> servir en 127.0.0.1:${port}`);
    server = spawn('uv', ['run', 'bank-agent', 'serve'], {
      cwd: ROOT,
      env: baseEnv({ BAP_INDEX_DIR: indexDir, BAP_PORT: String(port) }),
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    server.stdout.on('data', (chunk) => { output += chunk; });
    server.stderr.on('data', (chunk) => { output += chunk; });
    await waitForHealth(port, server, 60000);
    await integrationChecks(port);
    startupWithoutKey(indexDir);
    return 0;
  } catch (error) {
    console.error(`integration_check falló: ${error.message}`);
    if (output) console.error(`--- salida del servicio ---\n${output.slice(-4000)}`);
    return 1;
  } finally {
    if (server) stopTree(server);
    fs.rmSync(tmp, { recursive: true, force: true });
  }
}

async function main() {
  const target = process.argv[2];
  if (!TARGETS.includes(target)) {
    console.error(`Target desconocido "${target ?? ''}". Targets disponibles: ${TARGETS.join(', ')}`);
    return EXIT_CONFIG;
  }
  if (target === 'verify') return verify();
  if (target === 'build') return build();
  return integrationCheck();
}

main().then((code) => {
  process.exitCode = code;
});
