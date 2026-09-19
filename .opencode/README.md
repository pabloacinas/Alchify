# OpenCode configuration

This project keeps model selection manual. `opencode.json` does not set a global model and the `plan` and `build` agents do not pin one, so changing models in the OpenCode UI does not change repository behavior.

## Shared behavior

- `../AGENTS.md` and nested `AGENTS.md` files describe architecture, safety and verification requirements.
- `prompts/plan.txt` makes plans self-contained and evidence-based.
- `prompts/build.txt` enforces implementation, cross-service checks and verification.
- Compaction is enabled with a larger retained tail for long implementation sessions.

## Custom-provider model metadata

APIMart is configured as a custom OpenAI-compatible provider, so OpenCode cannot obtain its model limits from Models.dev. Every currently listed model therefore has this conservative operational metadata:

```json
"limit": {
  "context": 128000,
  "output": 8192
}
```

These values are a compatibility ceiling for OpenCode's context accounting, not a claim about each model's advertised maximum. A model may support more; using a lower value causes earlier, safer compaction. Do not raise a model above limits verified in current provider documentation.

When adding another model:

1. Add it under `provider.apimart.models` without changing the global or agent model fields.
2. Verify the provider's real context and output limits.
3. Set positive `limit.context` and `limit.output` values no higher than those verified limits. If the model supports at least the repository baseline, the conservative 128000/8192 values are suitable.
4. Run `opencode models apimart --verbose` and confirm that the model no longer resolves to `context: 0` or `output: 0`.

Provider-specific reasoning variants are intentionally not imposed globally: their parameters and semantics differ. Configure a variant only for a model whose APIMart request contract has been verified.
