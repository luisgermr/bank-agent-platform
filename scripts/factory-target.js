const target = process.argv[2] ?? 'unknown';
process.stderr.write(`Target provisional "${target}": configura el comando real del proyecto en project.yaml antes de usar este gate.\n`);
process.exitCode = 2;
