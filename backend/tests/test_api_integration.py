from __future__ import annotations


def test_health_summary_ipos_prediction_and_similarity(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    body = h.json()
    assert body["compliance"]["allow_gmp_features"] is False
    assert body["compliance"]["private_research_mode"] is True

    summary = client.get("/api/v1/ipos/summary")
    assert summary.status_code == 200
    assert summary.json()["data_mode"] == "simulated_demo"

    ipos = client.get("/api/v1/ipos")
    assert ipos.status_code == 200
    items = ipos.json()
    assert len(items) >= 8

    # Prediction for demo IPO must sum 8 bins to 100% and P(+)+P(-)+P(0)=100%
    pred = client.get("/api/v1/predictions/vayuvega-aerospace-sim?forecast_stage=day_2_eod")
    assert pred.status_code == 200
    pdata = pred.json()
    assert pdata["uses_gmp"] is False
    total_cls = round(pdata["prob_positive"] + pdata["prob_negative"] + pdata["prob_flat"], 1)
    assert total_cls == 100.0
    total_bins = round(sum(b["probability_pct"] for b in pdata["return_distribution_bins"]), 1)
    assert total_bins == 100.0
    assert len(pdata["shap_contributions"]) > 0

    # Similarity search
    sim = client.get("/api/v1/similarity/vayuvega-aerospace-sim")
    assert sim.status_code == 200
    assert sim.json()["comparable_count"] > 0

    # Model performance endpoint
    mp = client.get("/api/v1/model-performance")
    assert mp.status_code == 200
    assert mp.json()["available"] is True
    assert mp.json()["uses_gmp"] is False

    # Open IPOs match the 8 verified December 2026 active IPOs
    open_ipos = client.get("/api/v1/ipos?status=open")
    assert open_ipos.status_code == 200
    open_items = open_ipos.json()
    assert len(open_items) == 8
    open_slugs = {i["slug"] for i in open_items}
    assert {
        "apar-advertisers",
        "ndr-invit-trust",
        "anjali-labtech",
        "carlsberg-india",
        "hotel-polo-towers",
        "harit-industries",
        "ujin-pharma",
        "appl-containers",
    }.issubset(open_slugs)

    # IPO News feed returns verified news items
    news = client.get("/api/v1/news")
    assert news.status_code == 200
    assert len(news.json()) >= 8

    # IPO Detail endpoint works for both real open IPOs and demo IPOs
    for slug in ["appl-containers", "carlsberg-india", "vayuvega-aerospace-sim"]:
        det = client.get(f"/api/v1/ipos/{slug}")
        assert det.status_code == 200
        assert det.json()["slug"] == slug
        assert det.json()["company"]["name"]

    # IPO Compare endpoint works
    cmp_resp = client.get("/api/v1/ipos/compare?slugs=appl-containers,carlsberg-india")
    assert cmp_resp.status_code == 200
    assert len(cmp_resp.json()) == 2
