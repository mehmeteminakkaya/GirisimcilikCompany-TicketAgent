"""Sahte sandbox: gerçek sandbox'ın sözleşmesine uyan, bellek içinde çalışan kopya.

Gerçek API'ye hiçbir istek atmaz. Veriler hackathon sitesinin canlı veri kümesinden alınmıştır
(bkz. site/08). Okuma yanıtlarının alan adları iki "lehçe"de üretilebilir (bkz. ``dialects.py``);
bazı davranışlar varsayımdır ve keşif (plan/EK-A, A10) sonrası düzeltilecek.
"""

from .customers import BuyerScript, CustomerReply, ScriptedCustomer
from .dialects import DIALECTS
from .server import FakeSandbox

__all__ = ["FakeSandbox", "ScriptedCustomer", "BuyerScript", "CustomerReply", "DIALECTS"]
