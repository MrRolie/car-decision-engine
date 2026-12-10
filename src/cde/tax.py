"""Sales tax on a car purchase. Quebec rules read at Revenu Québec on 2026-12-09 (cited below).

Other provinces: the person gives the tax they were quoted (`tax` on the car)."""

GST = 0.05
QST = 0.09975

RQ = ("https://www.revenuquebec.ca/fr/citoyens/taxes/biens-et-services-taxables-detaxes-ou-exoneres/"
      "tps-et-tvq/transport-et-vehicules-routiers/vehicules-routiers-citoyens/")

CITATIONS = {
    "rates": ("GST 5% and QST 9.975%, both on the selling price",
              "https://www.revenuquebec.ca/fr/entreprises/taxes/tpstvh-et-tvq/perception-de-la-tps-et-de-la-tvq/"
              "calcul-des-taxes/"),
    "dealer": ("GST on the agreed price; QST on the agreed price, or on the estimated value if higher",
               RQ + "achat-dun-vehicule-routier/achat-dun-vehicule-routier-usage-dun-commercant/"),
    "private": ("no GST from a seller not registered for it; QST paid to the SAAQ on the higher of the "
                "estimated value and the price",
                RQ + "achat-dun-vehicule-routier/achat-dun-vehicule-routier-usage-dun-particulier/"),
    "trade_in": ("the credit for a car traded in at a registered dealer lowers the base of both taxes",
                 RQ + "echange-de-vehicules-routiers/echange-de-vehicules-routiers-entre-un-commercant-et-un-"
                 "particulier/"),
    "estimated_value": ("estimated value: a paid trade guide's average wholesale price less $500",
                        RQ + "valeur-estimative-dun-vehicule-routier-usage/"),
    "lease": ("GST and QST on every lease payment and on any sum paid at the end of the contract",
              RQ + "location-dun-vehicule-routier/"),
}


class TaxError(Exception):
    pass


def purchase_tax(province: str, price: float, seller: str, trade_credit: float = 0.0) -> tuple[float, str]:
    """Tax on buying a car at `price`; returns (tax, note). The estimated value (a paid guide) is not
    available, so the agreed price is the base; the note says the tax is higher if the price is below it."""
    if province.upper() != "QC":
        raise TaxError(f"no tax rule for {province} yet: give the tax you were quoted as `tax` on the car")
    if seller == "dealer":
        base = max(price - trade_credit, 0.0)
        cites = ["rates", "dealer"] + (["trade_in"] if trade_credit else [])
        return base * (GST + QST), _note(cites)
    if seller == "private":
        if trade_credit:
            raise TaxError("a trade-in credit applies only at a dealer")
        return price * QST, _note(["rates", "private"])
    raise TaxError(f"seller must be 'dealer' or 'private', not {seller!r}")


def _note(keys: list[str]) -> str:
    return ("Revenu Québec: " + "; ".join(CITATIONS[k][0] for k in keys)
            + ". Base taken as the agreed price; if that is below the guide's estimated value, the QST is "
              "higher than shown.")
