# LinguaChat en Codex Cloud

El único origen de código es `Interwtk/LinguaChat`. Leer primero [maestro](LINGUACHAT-MASTER.md), comprobar main y la PR activa #140 en vivo; usar historial completo y la revisión exacta del candidato para revisión autorizada. No duplicar sus cambios leyendo solo main, crear nuevas ramas por defecto ni integrar sin aprobación. No se necesitan archivos del PC, cuentas de prueba, claves ni Claude Code. Actualizar el traspaso del maestro después de cada modificación.

## Preparar el entorno

1. Seleccionar únicamente ese repositorio en un entorno de Codex Cloud. Usar Linux x86_64, Bash, Git, jq, Node 22 con npm y CPython 3.12 con pip y venv.
2. Desde la raíz, ejecutar `bash scripts/codex-setup.sh` durante la preparación y al renovar la caché. Permitir acceso a los registros públicos de npm y PyPI y a GitHub durante este paso. No agregar secretos. Si la plataforma usa instrucciones de configuración, pedir que ejecute ese comando.
3. Revisar el informe y publicar el entorno para reutilizarlo. Durante las tareas, mantener el acceso de red del agente desactivado cuando sea posible. Las pruebas normales son locales.
4. En cada sesión aplicar los valores siguientes. Un export de la instalación puede no persistir en el proceso del agente.

```bash
export LINGUACHAT_PROVIDER=local OPENAI_ENABLED=false
export LINGUACHAT_AUTH_REQUIRED=false VITE_AUTH_SEND_TOKEN=false
```

La preparación usa `npm ci` y `linguachat-backend/.venv` con requirements y restricciones de QA.
El requirements de la raíz corresponde a las funciones de despliegue. El archivo
`requirements-jwt.lock` contiene hashes de cuatro ruedas para Linux, no un bloqueo
completo. Para verificar esos artefactos por separado se puede usar
`linguachat-backend/.venv/bin/python -m pip download --only-binary=:all: --no-deps --require-hashes -r linguachat-backend/requirements-jwt.lock -d .qa/wheels`.

## QA aislada de la PR de seguridad

En GitHub Actions las pruebas de Redis y Chrome son obligatorias. Para reproducirlas en Cloud con dependencias ya disponibles en Linux, exportar `LC_QA_REDIS=1 LC_QA_CHROME=1` antes del ciclo. Se necesitan redis-server y google-chrome. La alternativa del test de Redis usa una imagen oficial anclada por digest, ejecutada sin red en Docker con un socket UNIX temporal y puerto 0. No enlazar servicios reales ni montar datos de usuario. Sin esas herramientas indicar las pruebas omitidas. La suite del navegador compila componentes en un directorio temporal y descarta el perfil al terminar.

La integración en Actions también contrasta las plantillas, las garantías del producto y los espacios del diff después del build. Mantener checkout completo para la prueba P3. Los cinco trabajos de Actions y el script de Cloud son mecanismos de ejecución distintos. Registrar cuál se ejecutó.

## Desarrollo local en el contenedor

Desde la raíz, en dos terminales con los valores anteriores, ejecutar un comando por terminal.

```bash
(cd linguachat-backend && .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000)
(cd linguachat-frontend && npm run dev -- --host 127.0.0.1)
```

Para las pruebas no se necesitan esos procesos. En un checkout sin cambios pendientes ejecutar

```bash
git status --short
git rev-parse HEAD
bash scripts/codex-qa.sh && bash scripts/codex-qa.sh
git status --short
git rev-parse HEAD
```

El script usa `CI=true` como GitHub Actions. Las dos pruebas ciegas de español
informan NOT MEASURED cuando faltan los conjuntos sellados. Nunca copiar esos
conjuntos al entorno. Las cuatro mediciones privadas adicionales de
`scripts/qa-cycle.mjs` tampoco forman parte del ciclo público.
En un equipo autorizado que ya tenga esos archivos, usar dos nombres de ciclo
nuevos y comparar con `node scripts/qa-cycle.mjs --compare nombre1 nombre2`.
Cada nombre reutilizado reemplaza sus propios logs.

El rollback obligatorio recorre la historia de HEAD hasta `6c5b046` y verifica
el árbol de src `299133bc60e49160902337d4d07b58f0a4e2f7a8`. Si el entorno entrega
solo un snapshot, configurar checkout Git con historial completo. El instalador
intenta completar clones superficiales sin cambiar de rama. Nunca sustituir
`--require` por una omisión. Para el control de formato de una rama de trabajo
usar además `git diff --check origin/main...HEAD` con la base verificada.

## Límites del entorno

No configurar integraciones de escritura, webhooks, proveedores reales, JWT
o despliegues para resolver un fallo de QA. Un entorno publicado es independiente
del lanzamiento del producto. La revisión de producción y la validación con
cuentas reales requieren permisos propios.

[Guía oficial de entornos de OpenAI](https://learn.chatgpt.com/docs/environments/cloud-environments) ·
[Configuración Git en Vercel](https://vercel.com/docs/project-configuration/git-configuration)
