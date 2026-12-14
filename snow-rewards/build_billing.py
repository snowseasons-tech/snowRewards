from pathlib import Path
import json
from billing import OFFERS
from entitlement import TIERS
root=Path(__file__).resolve().parent
page=(root/'billing-preview.html').read_text().replace('OFFERS_JSON',json.dumps(OFFERS)).replace('FEATURES_JSON',json.dumps(TIERS))
(root.parent/'Snow-Rewards-Billing.html').write_text(page)
