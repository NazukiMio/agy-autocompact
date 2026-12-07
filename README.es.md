<h1 align="left">agy-autocompact</h1>

<p align="left">
  <a href="./README.md">English</a> · <a href="./README.zh-CN.md">简体中文</a> · Español
</p>

<h2 align="left">Si tú también usas Antigravity, me imagino que llevas tiempo esperando algo así. Ya está aquí.</h2>

<p align="left"><strong>Ahora puedes ver más fácilmente en qué se va el contexto y ajustar el umbral de compactación automática</strong></p>

<p align="center">
  <a href="./assets/readme/context-panel-es.png">
    <img src="./assets/readme/context-panel-es.png" width="680" alt="Vista general del contexto y los tres mayores consumos a la izquierda; categorías desplegadas y uso por herramienta a la derecha">
  </a>
  <br>
  <sub>Vista general a la izquierda y desglose a la derecha. Datos de ejemplo; haz clic en la imagen para ampliar.</sub>
</p>

Fija un umbral con `/autocompact` y activa la compactación automática. Cuando el uso alcance el umbral, el plugin esperará a que termine este turno y ejecutará `/compact` automáticamente.

«Ya no tienes que vigilar el contador de tokens, ya no le tengo miedo a nada»

## Deja que Antigravity lo instale

Envíale esto:

> Por favor, clona <https://github.com/NazukiMio/agy-autocompact> y ejecuta `./install.sh` (macOS / Linux) o `.\install.ps1` (Windows) para instalarlo como plugin global.

<sub>Necesitas Antigravity Desktop y Python 3.10 o posterior (macOS / Linux; soporte experimental en Windows).</sub>

<details>
<summary>Instalar desde una terminal o archivo de Release</summary>

Opción 1: Desde el código fuente

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh        # macOS / Linux
# .\install.ps1     # Windows PowerShell
```

Opción 2: Descarga `agy-autocompact.tar.gz` (o `agy-autocompact.zip` en Windows) desde [GitHub Releases](https://github.com/NazukiMio/agy-autocompact/releases), descomprímelo y ejecuta el instalador dentro de la carpeta.

</details>

## Qué hace agy-autocompact

Antigravity compacta las conversaciones en segundo plano cuando se acercan al límite de contexto del modelo. Sin embargo, la versión de escritorio no permite cambiar ese umbral ni muestra un desglose detallado del contexto de la conversación. [Documentación oficial de compactación](https://antigravity.google/docs/commands/compact/)

agy-autocompact ofrece un comando `/autocompact` al estilo de Claude Code para personalizar el umbral de compactación, junto con un panel para consultar el detalle de uso. También puedes ver cuánto contexto queda y cuánto falta para alcanzar tu umbral de compactación automática.

## Cómo usarlo

1. Haz clic en **+** (o **⋮**) **→ Autocompact** en el panel lateral de la conversación y el panel detectará automáticamente la conversación activa.
2. Introduce y guarda un umbral en **Esta conversación**, o envía `/autocompact [TOKENS]` directamente en el chat.
3. Activa **Compactación nativa automática** y agy-autocompact iniciará la compactación automáticamente al alcanzar el límite. Este interruptor viene desactivado por defecto.

| Comando | Qué pasa |
| --- | --- |
| `/autocompact 200k` | Fija el umbral de esta conversación en 200.000 tokens |
| `/autocompact status` | Muestra el último consumo de entrada del modelo y el umbral actual |
| `/autocompact reset` | Borra el umbral personalizado de esta conversación |

Configura el valor global **Predeterminado para nuevas** para aplicar automáticamente el mismo umbral a las conversaciones futuras. Esto no afecta al umbral personalizado de cada conversación. Las conversaciones que heredan el valor predeterminado pueden seguir ajustándose por modelo. Un umbral fijado para una conversación concreta tiene prioridad sobre el ajuste global. Puedes cambiar el idioma del panel desde la parte superior en cualquier momento (actualmente compatible con inglés, chino y español).

<details>
<summary>Referencias y agradecimientos</summary>

- [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6) sirvió de referencia para enviar `/compact` como comando estructurado. La integración RPC local se apoyó en las [notas de Antigravity Mobile](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md).
- [Context Lens](https://github.com/danilofaugusto/context-lens) ayudó a identificar datos de uso en las transcripciones locales. [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) inspiró la visualización del uso en el panel lateral.
- El desglose nativo se basa en la [investigación de Magpie sobre el almacenamiento local](https://github.com/yetone/magpie/issues/6022). La compactación automática y el seguimiento de la conversación activa se verificaron en Antigravity Desktop 2.38.0.

</details>
