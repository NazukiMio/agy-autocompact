---
name: autocompact
description: Performs Claude Code-style structured context compaction and hands off work cleanly to a fresh Antigravity conversation when the context threshold is reached.
---

# Autocompact Handoff Procedure

Follow this procedure when `[AUTOCOMPACT_TRIGGERED]` is injected by the lifecycle hook, or when the user asks to compact and continue in a fresh conversation.

## 1. Generate a Structured Handoff Summary

Distill the current conversation into these sections (keep it concise, factual, and self-contained):

1. **Primary Request & Intent**: What the user is trying to achieve overall.
2. **Key Technical Decisions**: Architectural choices, constraints, and user preferences established so far.
3. **Files & Code Sections**: Exact file paths created, modified, or inspected, and why they matter.
4. **Errors & Fixes**: Failures encountered and how they were resolved (so the new session does not repeat them).
5. **Pending Tasks**: Remaining work items in priority order.
6. **Current Work**: What was actively in progress right when compaction triggered.
7. **Next Step**: The exact next concrete action to take immediately after handoff.

## 2. Create the Fresh Conversation (when mode is `auto_handoff`)

Use `ConversationService.CreateConversation` via `run_command` to start a clean conversation seeded with the summary:

```bash
curl -sS -X POST \
  "http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/CreateConversation" \
  -H "Content-Type: application/json" \
  -H "Connect-Protocol-Version: 1" \
  -H "x-antigravity-csrf-token: $ANTIGRAVITY_CSRF_TOKEN" \
  -d '{
    "projectId": "'"$ANTIGRAVITY_PROJECT_ID"'",
    "title": "<concise task title> (continued)",
    "tags": ["autocompact"],
    "prompt": [{"text": "<PASTE THE STRUCTURED SUMMARY HERE>\n\nContinue from Next Step."}]
  }'
```

- If `ANTIGRAVITY_PROJECT_ID` is empty, omit `"projectId"`.
- If the sandbox blocks localhost HTTP, rerun only that `curl` command with `BypassSandbox: true`.
- Report the new conversation ID/title and a brief summary to the user, then stop so work continues cleanly in the new conversation.

## 3. Notify-Only Mode (`notify_only`)

If the trigger message specifies `mode=notify_only`, do **not** call `CreateConversation`. Instead:
1. Present the concise structured summary above to the user.
2. Recommend running `/compact` to compress the current session before continuing.

## 4. Per-Dialog Custom Limits

If the user asks to set, change, or clear the autocompact token limit for the current dialog:
- Call the `set_dialog_autocompact_limit` tool on the `autocompact` MCP server with `conversationId` (from `ANTIGRAVITY_CONVERSATION_ID`), `limitTokens` (or `clear: true`), and an optional short `label`.
- Precedence is always: **Dialog override > Model override > Global default**.

