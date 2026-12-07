<h1 align="left">agy-autocompact</h1>

<p align="left">
  <a href="./README.md">English</a> · <a href="./README.zh-CN.md">简体中文</a> · Español
</p>

<h2 align="left">Si tú también usas Antigravity, me imagino que llevas tiempo esperando algo así. Ya está aquí.</h2>

<p align="center"><strong>Ahora puedes ver de un vistazo en qué se va el contexto.</strong></p>

<p align="center">
  <a href="./assets/readme/context-panel-es.png">
    <img src="./assets/readme/context-panel-es.png" width="680" alt="Vista general del contexto y los tres mayores consumos a la izquierda; categorías desplegadas y uso por herramienta a la derecha">
  </a>
  <br>
  <sub>Vista general a la izquierda y desglose a la derecha. Datos de ejemplo; haz clic en la imagen para ampliar.</sub>
</p>

Fija un umbral con `/autocompact` y activa la compactación automática. Cuando el uso llegue al límite, el plugin esperará a que termine este turno y ejecutará el `/compact` nativo por ti.

«Ya no tienes que vigilar el contador de tokens, ya no le tengo miedo a nada»

## Deja que Antigravity lo instale

Envíale esto:

> Por favor, clona <https://github.com/NazukiMio/agy-autocompact> y ejecuta `./install.sh` para instalarlo como plugin global.

<sub>Necesitas Antigravity Desktop (macOS / Linux) y Python 3.10 o posterior.</sub>

<details>
<summary>Instalar desde una terminal o archivo de Release</summary>

Opción 1: Desde el código fuente

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh
```

Opción 2: Descarga `agy-autocompact.tar.gz` desde [GitHub Releases](https://github.com/NazukiMio/agy-autocompact/releases), descomprímelo y ejecuta `./install.sh` dentro de la carpeta.

</details>

## Qué hace agy-autocompact

Antigravity ya compacta en segundo plano cuando una conversación se acerca al límite de contexto. En los ajustes de escritorio no se puede cambiar el umbral y el uso cuesta encontrarlo. [Documentación oficial de compactación](https://antigravity.google/docs/commands/compact/)

Llevamos el uso al panel lateral. Debajo de la barra de progreso verás primero los tres elementos que más ocupan. Si quieres rastrear el consumo hasta una herramienta o habilidad concreta, despliega **Desglose de uso**. El panel muestra por separado cuánto contexto queda y cuánto falta para tu umbral de compactación. Consultar el uso solo lee datos locales, sin gastar ningún turno adicional del modelo.

## Cómo usarlo

1. Haz clic en **+ → Autocompact** en la barra lateral de la conversación y el panel detectará automáticamente la conversación activa.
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
