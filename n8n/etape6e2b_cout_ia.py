# Nœud « 6e-2b. Calcul du coût IA » (Code, Python natif, Run Once for All Items)
# But : appliquer la grille de prix aux tokens relevés par 6e-2a, appel par appel, puis faire le total.
# Aucun import (instance Jedha). Entrée : UN élément {calls: [...]}. Sortie : {ai_cost: {...}}.

# --- Grille de prix en dollars par MILLION de tokens (tarifs publics OpenAI vérifiés le 14/12/2026) ---
PRICES_CHECKED_ON = "2026-12-14"
PRICES = {
    "gpt-4o-mini": {"input": 0.15, "cached_input": 0.075, "output": 0.60},
    "text-embedding-3-small": {"input": 0.02, "cached_input": 0.02, "output": 0.0},
}

calls = _items[0]["json"]["calls"]
priced_calls = []
unknown_models = []                                    # modèle absent de la grille : coût non calculé

for call in calls:
    model = call["model"] or ""
    short_model = model.split("/")[-1]                 # LiteLLM préfixe : « openai/gpt-4o-mini » -> « gpt-4o-mini »
    price = PRICES.get(short_model)
    cached = call["cached_tokens"] or 0                # tokens déjà en cache chez OpenAI (moitié prix)
    fresh = (call["input_tokens"] or 0) - cached       # tokens d'entrée facturés plein tarif
    if price is None:
        cost = None
        if short_model not in unknown_models:
            unknown_models.append(short_model)
    else:
        cost = (fresh * price["input"]
                + cached * price["cached_input"]
                + (call["output_tokens"] or 0) * price["output"]) / 1_000_000
        cost = round(cost, 8)
    line = dict(call)
    line["model"] = short_model
    line["cost_usd"] = cost
    priced_calls.append(line)

total = sum(line["cost_usd"] for line in priced_calls if line["cost_usd"] is not None)

return [{"json": {"ai_cost": {
    "currency": "USD",
    "prices_checked_on": PRICES_CHECKED_ON,
    "total_usd": round(total, 6),
    "input_tokens": sum(line["input_tokens"] or 0 for line in priced_calls),
    "output_tokens": sum(line["output_tokens"] or 0 for line in priced_calls),
    "unknown_models": unknown_models,
    "calls": priced_calls,
}}}]
