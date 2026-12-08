# 入力データと出典

| データ | 使い方 | 取得 | 権利 |
|---|---|---|---|
| PLATEAU 建築物モデル（CityGML, bldg, LOD1/LOD2） | 建物の形・高さ・用途 | `tools/fetch_plateau.py`（PLATEAU VIEW データカタログ API → 配信元） | [PLATEAU Policy](https://www.mlit.go.jp/plateau/site-policy/)。出典「国土交通省 PLATEAU」を書けば加工・利用可 |
| 町丁目境界 | 丁目の範囲 | 計画スレッドで作成済み（`data/chome_boundaries_wgs84.geojson`）。元は Geolonia japanese-boundaries（平成27年国勢調査の境界） | 元データのライセンスに従う |
| 区の境界 | 地図 | npm `japan-choropleth`（国土数値情報 行政区域） | CC BY 4.0 |

- Google Earth / Google マップは規約で抽出・派生が禁止。**目で見て参考にするだけ**
- 取得したファイル（`data/plateau/raw/` など）は大きいので git に入れない。`data/plateau/manifest.json` に URL・年度・sha256 を残すので、同じものを取り直せる
- PLATEAU の座標は EPSG:6697（緯度・経度・標高 T.P.）。`plateau_extract.py` がワールド座標に直す

## API

- CityGML の一覧: `https://api.plateauview.mlit.go.jp/datacatalog/citygml/m:<メッシュ>?types=bldg`
  （[仕様](https://docs.plateauview.mlit.go.jp/api/rest/operations/datacatalogcitygmlconditions/)）
- 返り値の `files.bldg[]` に `code`（メッシュ）・`url`・`maxLod`・`features`（棟数）・`lod0〜lod4` がある
- 対象は丁目の範囲を覆う3次メッシュ（建物側 48、遠景を入れると 70）

## このクラウド環境での制約（2026-12-08）

geospatial.jp・api.plateauview.mlit.go.jp・mlit.go.jp・地理院・Overpass はこの環境から 403 で届かなかった。
取得は PC で行う。読み取り・変換・書き込みのテストは、自作の架空の CityGML（`tests/fixtures/sample_bldg.gml`）で行った。
