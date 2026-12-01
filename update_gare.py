with open(r"F:\TMS'B\frontend\src\app\dispatch\page.tsx", "r") as f:
    content = f.read()
old = """                  {GARE_FILTERS.map((g) => {
                    const count =
                      g.id === "ALL"
                        ? visibleStockParcels.filter((p) => isProvinceParcel(p)).length
                        : visibleStockParcels.filter(
                            (p) =>
                              isProvinceParcel(p) &&
                              \`\${p.delivery_address} \${p.axis_label}\`.toLowerCase().includes(g.id.toLowerCase())
                          ).length;"""
new = """                  {GARE_FILTERS.map((g) => {
                    const keywords = g.keywords?.length ? g.keywords : [g.id.toLowerCase()];
                    const count =
                      g.id === "ALL"
                        ? visibleStockParcels.filter((p) => isProvinceParcel(p)).length
                        : visibleStockParcels.filter((p) => {
                            if (!isProvinceParcel(p)) return false;
                            const text = \`\${p.delivery_address} \${p.axis_label} \${p.nom_partenaire || ""}\`.toLowerCase();
                            return keywords.some((k) => text.includes(k.toLowerCase()));
                        }).length;"""
if old in content:
    content = content.replace(old_code, new_code)
    with open(r"F:\TMS'B\frontend\src\app\dispatch\page.tsx", "w") as f:
        f.write(content)
    print("Updated")
else:
    print("Old code not found")
"