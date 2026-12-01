with open(r"F:\TMS'B\frontend\src\app\dispatch\page.tsx", "r") as f:
    content = f.read()
    if "GARE_FILTERS" in content:
        print("GARE_FILTERS found in file")
        idx = content.find("GARE_FILTERS")
        print(content[idx:idx+600])
    else:
        print("GARE_FILTERS not found")