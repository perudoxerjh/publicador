# Bot de referencias para Telegram

Este bot recibe una foto por privado, arma el texto con el numero de referencia, muestra una vista previa y solo publica en el canal cuando confirmas.

## 1. Crear el bot

1. En Telegram abre `@BotFather`.
2. Usa `/newbot`.
3. Copia el token que te da BotFather.
4. Agrega el bot como administrador de tu canal.

## 2. Configurar

Copia `.env.example` como `.env` y cambia los datos:

```env
BOT_TOKEN=tu_token_real
CHANNEL_ID=@NombreDeTuCanal
START_NUMBER=673
```

Si tu canal no tiene username publico, usa el ID del canal. Normalmente empieza con `-100`.

Para que solo tu puedas usar el bot:

1. Ejecuta el bot.
2. Escribe `/id` al bot.
3. Copia tu numero en `OWNER_ID`.

## 3. Instalar y ejecutar

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python bot.py
```

## 3.1 Subir a Railway

1. Sube este proyecto a GitHub.
2. En Railway crea un nuevo proyecto desde ese repositorio.
3. En `Variables` agrega:

```env
BOT_TOKEN=tu_token_real
CHANNEL_ID=@NombreDeTuCanal
START_NUMBER=673
OWNER_ID=tu_id_de_telegram
```

Si el canal es privado, usa el ID que empieza con `-100`:

```env
CHANNEL_ID=-1001234567890
```

Railway usara el `Procfile` y ejecutara:

```text
python bot.py
```

Para que el contador no se pierda cuando Railway reinicie, agrega un volumen en Railway y monta la ruta:

```text
/data
```

Luego agrega esta variable:

```env
STATE_FILE=/data/state.json
```

No subas `.env`, `.venv`, `state.json` ni imagenes de prueba a GitHub.

## 4. Como usarlo

Manda una foto al bot con caption asi:

```text
ENTREGA FICHA Y NUMEROS OSIPTEL. ✞
```

El bot preparara:

```text
[#674 VENTA] ENTREGA FICHA Y NUMEROS OSIPTEL. ✞
💠DESEAS EL SERVICIO?!
💠MAS SERVICIOS: @ServiciosDoxer
💠ESCRIBEME: @PeruDoxer
```

Luego el bot agregara la marca de agua arriba y te preguntara si quieres publicar o cancelar.

## Comandos

```text
/start
/ayuda
/id
/estado
/ultimas
/setnumero 673
/setpie 💠DESEAS EL SERVICIO?!
💠MAS SERVICIOS: @ServiciosDoxer
💠ESCRIBEME: @PeruDoxer
/agregarplantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞
/editarplantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞
/plantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞
/plantillas
/usarplantilla
/verplantilla osiptel
/borrarplantilla osiptel
/borrarultima
/cancelar
```

Usa `/setnumero 673` si la ultima referencia publicada fue `#673`. La siguiente sera `#674`.

## Mejoras incluidas

- El texto sale en negrita.
- El bot pregunta antes de publicar.
- Puedes tocar `Editar texto` si escribiste mal el caption.
- Puedes ver el proximo numero con `/estado`.
- Puedes ver las ultimas publicaciones con `/ultimas`.
- Puedes cambiar el texto fijo de abajo con `/setpie`.
- Puedes guardar plantillas con `/plantilla`.
- Puedes editar plantillas con `/editarplantilla`.
- Puedes previsualizar una plantilla con `/verplantilla`.
- Puedes ver todos los comandos con `/ayuda`.
- Puedes mandar solo el nombre de una plantilla como caption, por ejemplo `osiptel`.
- Puedes mandar una foto sin caption y elegir plantilla con botones.
- Puedes abrir los botones de plantillas con `/usarplantilla`.
- El detalle se convierte a MAYUSCULAS automaticamente.
- El bot agrega marca de agua arriba: `REFERENCIAS DOXER PERU 🇵🇪`.
- El bot corrige textos comunes, por ejemplo `entrega numero osiptel` pasa a `ENTREGA NUMEROS OSIPTEL. ✞`.
- Puedes borrar la ultima publicacion hecha por el bot con `/borrarultima`.
- Puedes cancelar una publicacion pendiente con `/cancelar`.
- El bot avisa si el texto es demasiado largo para una foto de Telegram.

## Plantillas rapidas

Puedes guardar textos frecuentes:

```text
/agregarplantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞
```

Tambien funciona con el comando corto:

```text
/plantilla osiptel ENTREGA NUMEROS OSIPTEL. ✞
```

Luego mandas una foto con caption:

```text
osiptel
```

Y el bot usara:

```text
[#674 VENTA] ENTREGA NUMEROS OSIPTEL. ✞
```

Tambien puedes mandar la foto sin caption y tocar el boton `OSIPTEL`.
