import httpx
from bs4 import BeautifulSoup


url = "https://movie.douban.com/subject/1292052/"
headers = {
    "User-Agent": (
        "ECNU-PJ2-educational-project/1.0 "
        "(public metadata; low-rate requests)"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
}

response = httpx.get(
    url,
    headers=headers,
    follow_redirects=True,
    timeout=20.0,
)

soup = BeautifulSoup(response.text, "html.parser")

print("status:", response.status_code)
print("final URL:", response.url)
print("content type:", response.headers.get("content-type"))
print("page title:", repr(soup.title.get_text(strip=True) if soup.title else None))
print("body prefix (escaped):", ascii(response.text[:1200]))