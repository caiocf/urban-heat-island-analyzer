# Respostas do OpenStreetMap usadas só em testes

Estes arquivos são **respostas de exemplo escritas à mão** no formato documentado do `geo-vector`
(`vector_features`) e da Overpass API (`out geom`). **Não foram obtidas de nenhum servidor real**:
a validação real está adiada (ADR-011). Servem só para os testes sem rede de U2 e nunca entram em
uma execução real nem no modo `--demo-synthetic`.

| Arquivo | Conteúdo |
|---|---|
| `geo_vector_land_use.json` | Polígonos de uso do solo, um ponto, uma feição sem `osm_id` e uma identificada só pelo campo `id` |
| `geo_vector_buildings.json` | Edificações |
| `geo_vector_limit_refusal.json` | Texto de recusa por limite de feições (suposição sobre o texto real) |
| `overpass_land_use.json` | Via fechada, via aberta e relação multipolígono com furo |
| `overpass_runtime_error.json` | Resposta 200 com `remark` de erro de execução |
