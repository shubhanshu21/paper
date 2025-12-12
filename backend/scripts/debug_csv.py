import requests

url = "https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv"
headers = {'User-Agent': 'Mozilla/5.0'}

try:
    r = requests.get(url, headers=headers)
    print("Status:", r.status_code)
    print("First 5 lines:")
    print("\n".join(r.text.splitlines()[:5]))
except Exception as e:
    print(e)
