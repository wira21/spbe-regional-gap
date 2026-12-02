# 2021 regional revenue (fiscal-capacity check)

Source: Ministry of Finance, Directorate General of Fiscal Balance (DJPK), Portal Data SIKD,
<https://djpk.kemenkeu.go.id/portal/data/apbd>, APBD 2021, period 12 (full-year realisation), one export per
regional government (`csv_apbd?type=apbd&periode=12&tahun=2021&provinsi=PP&pemda=KK`).

| File | Contents |
|---|---|
| `djpk_2021_part1.psv` … `part3.psv` | The values as read from the portal: total revenue (*Pendapatan Daerah*), own-source revenue (*PAD*) and central transfers (*Pendapatan Transfer Pemerintah Pusat*), realisation, Rp million |
| `build_djpk.py` | Combines the parts into `djpk_2021.csv` (Rp) |
| `fetch_djpk.py` | Downloader for a network where the portal accepts plain HTTP clients |

The portal refused plain HTTP clients from the network used here, so the exports were read in a browser and copied
without change apart from rounding to Rp million. The portal returned HTTP 500 for 26 regencies and cities in Papua
and Papua Barat (Yahukimo, Pegunungan Bintang, Tolikara, Boven Digoel, Mappi, Asmat, Mamberamo Tengah, Yalimo,
Lanny Jaya, Nduga, Dogiyai, Puncak, Intan Jaya, Deiyai, Jayawijaya, Merauke, Mimika, Nabire, Paniai, Puncak Jaya,
Maybrat, Tambrauw, Sorong, Kota Sorong, Raja Ampat, Sorong Selatan), so they have no 2021 values here.
