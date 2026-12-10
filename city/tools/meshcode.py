"""地域メッシュコード（JIS X 0410）。PLATEAU の CityGML はメッシュ単位のファイルに分かれている。"""
import math


def mesh3(lon: float, lat: float) -> str:
    """緯度経度 → 3次メッシュ（約1km、8桁）。"""
    p, a = divmod(lat * 60, 40)          # 1次: 緯度40分
    q, b = divmod(a, 5)                  # 2次: 5分
    r, c = divmod(b * 60, 30)            # 3次: 30秒
    u = int(lon) - 100
    f, g = divmod(lon - int(lon), 7.5 / 60)
    s, h = divmod(g * 3600, 45)
    return f"{int(p):02d}{u:02d}{int(q)}{int(f)}{int(r)}{int(s)}"


def mesh3_cover(lon1, lat1, lon2, lat2):
    """範囲を覆う3次メッシュの一覧。"""
    out = set()
    dlat, dlon = 30 / 3600, 45 / 3600
    lat = lat1
    while lat <= lat2 + dlat:
        lon = lon1
        while lon <= lon2 + dlon:
            out.add(mesh3(min(lon, lon2), min(lat, lat2)))
            lon += dlon
        lat += dlat
    return sorted(out)


def mesh3_bounds(code: str):
    """3次メッシュ → (lon1, lat1, lon2, lat2)。"""
    p, u, q, v, r, w = int(code[0:2]), int(code[2:4]), int(code[4]), int(code[5]), int(code[6]), int(code[7])
    lat = p * 40 / 60 + q * 5 / 60 + r * 30 / 3600
    lon = u + 100 + v * 7.5 / 60 + w * 45 / 3600
    return lon, lat, lon + 45 / 3600, lat + 30 / 3600
