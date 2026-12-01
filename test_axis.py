from backend.app.domain.services.axis_detector import AxisAutoDetector

r = AxisAutoDetector.detect("toamasina")
print(f"axis: {r.axis.value}")
print(f"fee: {r.delivery_fee}")
print(f"fallback: {r.is_fallback}")
print(f"matched: {r.matched_keyword}")