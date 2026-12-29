# Onclick — Aplicación de Escritorio (Desktop)

Aplicación nativa en **Python 3 + CustomTkinter** conectada directamente a la **misma base de datos Aiven MySQL** del proyecto web Laravel (`defaultdb`, SSL `REQUIRED`). No crea tablas, no duplica la base de datos y respeta las reglas de negocio del backend original.

## Arquitectura y conexión

- Motor: MySQL 8.4 gestionado por Aiven (`DB_SSL_MODE=REQUIRED`, TLS verificado por el servidor).
- Credenciales: únicamente en `desktop/.env` (ignorado por Git). `desktop/.env.example` es la plantilla sin secretos.
- Driver: `PyMySQL` con `DictCursor` y consultas parametrizadas; transacciones explícitas con bloqueos pesimistas (`FOR UPDATE`) para reservas.
- Autenticación: validación directa de `users.password` con **bcrypt** (`$2y$`) y rol resuelto desde `tipo_personas` (`Administrador` / `SuperAdmin` => panel administrativo; `Usuario` => portal cliente). Sin OTP por correo (según decisión acordada; no se requieren `GAS_MAIL_URL` ni `GAS_MAIL_SECRET`).
- Zona horaria: `America/Bogota` (UTC-5).
- Sincronización: toda lectura y escritura afecta directamente a `defaultdb`, por lo que los cambios son visibles de inmediato desde la Web y la App Android, y viceversa.

## Funcionalidades

**Portal Cliente:** inicio con KPIs, listado de sedes activas filtrables por ciudad, canchas por sede, consulta de disponibilidad horaria (06:00–22:00, bloques exactos de 1 hora), creación de reservas con validación de solapamientos y pago simulado (Efectivo / Nequi / Daviplata / PSE / Tarjeta), listado de reservas propias, comprobante, cancelación lógica, simulación de pago digital, registro de cuenta y edición de perfil/contraseña.

**Panel Administrador:** dashboard con KPIs y gráficos (ingresos confirmados últimos 6 meses, demanda por día, top 8 canchas, reservas recientes), CRUD completo de sedes y canchas con desactivación segura cuando existen dependencias, agendamiento manual de reservas, listado global con filtros y cancelación, gestión de pagos con sincronización de facturas, gestión de usuarios/roles/estado, y perfil.

## Instalación y ejecución

```bash
cd desktop
python -m pip install -r requirements.txt
# copiar .env.example a .env y completar DB_HOST, DB_PORT, DB_DATABASE, DB_USERNAME, DB_PASSWORD
python main.py
```

### Ejecutable e instalador (ya compilados en `desktop/dist/`)

- `desktop\dist\Instalador Onclick.exe`: instalador; copia la app y `.env` a `%LOCALAPPDATA%\Onclick`, crea el acceso directo **Onclick** en el Escritorio y abre la aplicación.
- `desktop\dist\Onclick.exe`: aplicación portable; requiere `.env` en la misma carpeta.

Para recompilar desde el código fuente:

```bash
cd desktop
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name Onclick --add-data "assets\logo_sinfondo.png;public\img" main.py
copy .env dist\.env
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name "Instalador Onclick" --add-data "dist\Onclick.exe;." --add-data ".env;." installer.py
```

Los `.exe`, `dist/`, `build/` y `*.spec` están excluidos por `desktop/.gitignore`; publicar el instalador en **GitHub Releases**, nunca en el repositorio.

## Validación de conexión

```bash
cd desktop
python validate_connection.py
```

Verifica SSL, lectura de todas las tablas principales, estadísticas, disponibilidad, verificación bcrypt y operaciones INSERT/UPDATE/DELETE dentro de una transacción con `ROLLBACK`, dejando la base de datos intacta.

## Seguridad

- Las contraseñas nunca se muestran en la interfaz ni se almacenan en el código fuente.
- Las escrituras sensibles (pagos, cancelaciones, cambios de rol/estado, eliminaciones) requieren confirmación explícita.
- No se ejecutan migraciones ni se modifican registros existentes sin autorización.
- `.env` está excluido en `desktop/.gitignore` y en `.dockerignore`.

## Cómo publicar este módulo dentro del repo Laravel (sin dañar Render)

1. Actualiza tu repositorio local y crea tu propia rama (nunca hagas push directo a `main`):
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feat/desktop-app
   ```
2. Copia **únicamente** los archivos de tu app dentro de la carpeta `desktop/`.
3. **No modifiques** `app/`, `config/`, `database/`, `resources/`, `routes/`, `Dockerfile`, `.dockerignore` ni `composer.json`.
4. Verifica con `git status` que no se cuele `.env`, `venv/`, `dist/` ni `*.exe`.
5. Haz commit, push y abre un **Pull Request** hacia `main`:
   ```bash
   git add desktop/
   git commit -m "feat(desktop): agregar aplicación de escritorio Onclick"
   git push -u origin feat/desktop-app
   ```
