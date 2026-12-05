const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const env = { ...process.env };
if (fs.existsSync(path.join(root, '.env'))) {
  for (const line of fs.readFileSync(path.join(root, '.env'), 'utf8').split(/\r?\n/)) {
    const match = line.match(/^\s*(AWS_PROFILE|AWS_REGION|JAVA_HOME|MAVEN_HOME|SERVER_PORT)\s*=\s*(.*?)\s*$/);
    if (match && !env[match[1]]) env[match[1]] = match[2];
  }
}
env.SERVER_PORT ||= '8002';
if (env.JAVA_HOME) env.PATH = path.join(env.JAVA_HOME, 'bin') + path.delimiter + env.PATH;
const win = process.platform === 'win32';
const maven = env.MAVEN_HOME ? path.join(env.MAVEN_HOME, 'bin', win ? 'mvn.cmd' : 'mvn') : 'mvn';
const result = spawnSync(win ? `"${maven}"` : maven, [process.argv[2] === 'test' ? 'test' : 'spring-boot:run'], {
  cwd: root, env, stdio: 'inherit', shell: win
});
if (result.error) console.error('Configure JAVA_HOME (JDK17), MAVEN_HOME or PATH.');
process.exit(result.status ?? 1);
