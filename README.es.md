# agy-autocompact

[English](README.md) · [简体中文](README.zh-CN.md) · Español

## Si tú también usas Antigravity, me imagino que llevas tiempo esperando algo así. Ya está aquí.

**Consulta el uso de contexto y fija tu propio umbral** desde el panel lateral de la conversación.

Pega este mensaje en Antigravity para instalarlo.

> Clona <https://github.com/NazukiMio/agy-autocompact>, ejecuta `./install.sh` y abre Autocompact desde el menú `+` del panel lateral de la conversación.

Necesitas Antigravity Desktop y Python 3.10 o posterior.

<details>
<summary>Instalar desde una terminal</summary>

```bash
git clone https://github.com/NazukiMio/agy-autocompact.git
cd agy-autocompact
./install.sh
```

</details>

## ¿Por qué usarlo?

Antigravity ya compacta las conversaciones en segundo plano cuando se acercan al límite de contexto del modelo. Los ajustes de escritorio no permiten cambiar el umbral. Este plugin muestra el uso y deja elegir cuándo ejecutar el comando nativo `/compact`. [Cómo compacta Antigravity](https://antigravity.google/docs/commands/compact/)

## Configuración del umbral

1. Abre una conversación y elige **+ → Autocompact** en el panel lateral. El panel sigue la conversación activa y muestra el último uso medido y los tokens que faltan para alcanzar el umbral.
2. Introduce un umbral en **Esta conversación** y pulsa **Guardar**.
3. Activa **Compactación nativa automática**. Al alcanzar el umbral, el plugin ejecuta Compact cuando la conversación queda inactiva. Esta opción viene desactivada.

Para las conversaciones futuras, ajusta **Predeterminado para nuevas**. Los umbrales por modelo se aplican a las conversaciones que heredan ese valor. El umbral de una conversación concreta tiene prioridad. Puedes elegir español, inglés o chino en la cabecera del panel.

El monitor lee datos locales sin hacer peticiones al modelo. El [comando nativo Compact](https://antigravity.google/docs/commands/compact/) crea el punto de control. La activación automática se verificó en Antigravity Desktop 2.38.0.

<details>
<summary>Referencias y agradecimientos</summary>

- [AntiGem](https://github.com/antigem/antigem/releases/tag/v2.0.6) sirvió de referencia para enviar `/compact` como comando estructurado. La integración RPC local se basó en las [notas de Antigravity Mobile](https://github.com/GHSaiMo/antigravity-mobile/blob/main/docs/ls_rpc_integration_notes.md).
- [Context Lens](https://github.com/danilofaugusto/context-lens) ayudó a identificar los datos de uso de las transcripciones locales. [Obsidian Prism](https://github.com/RMvdesi/obsidian-prism) inspiró la visualización del uso en el panel lateral.
- El seguimiento de la conversación activa usa los metadatos que Antigravity adjunta a las llamadas a herramientas MCP. Se verificó en Antigravity Desktop 2.38.0.

</details>
