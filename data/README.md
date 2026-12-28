# Data sources and limitations

The project tests capacity policies using observed demand counts, not true beneficiary eligibility or actual military service capacity.

| Source | Access | Aggregation and purpose |
|---|---|---|
| Madrid municipal primary social-services demands | [Official annual data](https://datos.madrid.es/dataset/300387-0-servicios-sociales-demandas) · [2024 CSV](https://datos.madrid.es/dataset/300387-0-servicios-sociales-demandas/resource/300387-1-servicios-sociales-demandas-csv) | Date of demand × center district code, 2024. Most directly relevant source. Only aggregate counts written; no raw records or demographics persisted. |
| NYC Open Data 311 service requests | [Dataset](https://data.cityofnewyork.us/d/erm2-nwe9) · [API](https://dev.socrata.com/foundry/data.cityofnewyork.us/erm2-nwe9) | 2024 daily request counts × five boroughs, server-side aggregate. Broad public-service proxy, not exclusively social services. |
| Synthetic scenarios | welfare/data.py | Six synthetic service areas; Poisson, overdispersed gamma–Poisson, correlated shock and out-of-distribution shift. No claim of institutional representativeness. |
| Online Resource Allocation | [Research code and data description](https://github.com/seanrsinclair/Online-Resource-Allocation) | Literature extension for sequential allocation and food-bank-inspired simulations. Not imported into baseline pipeline. |
| RAU2 | [NeurIPS 2024 code](https://github.com/justinpayan/RAU2) | Comparison research on uncertain utilities and reviewer assignment. Different task; not treated as equivalent demand dataset. |

Run python -m welfare.acquire --source all. Outputs are daily group counts, retrieval status, and provenance/checksums. No raw data files are stored. Distinguish source retrieval failure from simulations; never silently substitute synthetic data for public observations. Missing date×group cells within a retrieved source are zero-filled as no observed requests, not as evidence of zero need; quality gate excludes incomplete source downloads. NYC API query excludes unspecified boroughs. Madrid rows without valid date or service-center district are excluded and counted. Capacity is hypothetical, as these datasets do not record available slots.

Real-data benchmark uses time-ordered 60% training, 20% validation (reserved), 20% testing. No fitted parameter selection is based on test data. Do not use these datasets to infer need among specific people or protected groups. Only non-personal aggregate service-area results are reported.

Attribution: Ayuntamiento de Madrid, Demandas de servicio en atención social primaria (open data, CC BY 4.0 where specified); City of New York, NYC Open Data, 311 Service Requests from 2020 to Present. See source pages and generated provenance.
