BASE = dict(
    ingredients=["Garlic", "Butter", "Sea salt"],
    allergens=["Milk"],
    net_weight_g=170,
    sodium_mg=130,
    label_version="L-002",
    sites=["CA-01"],
    process_params_json={"pack": "Jar"},
)
PROPOSED = {
    **BASE,
    "ingredients": BASE["ingredients"] + ["Soy Flour"],
    "sodium_mg": 160,
    "sites": ["TX-02"],
}
