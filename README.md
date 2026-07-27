<div align="center">

# Inhyeok Kang

**Ph.D. Student** · Dept. of Convergence Software, Hallym University

I work on **deterministic wireless networks** — IEEE 802.15.4 DSME, TSN, MQTT —
and build the systems that test the ideas.

<br>

[![Google Scholar](https://img.shields.io/badge/Google_Scholar-4285F4?style=flat-square&logo=googlescholar&logoColor=white)](https://scholar.google.com/citations?user=L06PgGIAAAAJ&hl=ko)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square)](https://www.linkedin.com/in/inhyeok-kang-a83937336/)
[![Website](https://img.shields.io/badge/Website-24292F?style=flat-square&logo=github&logoColor=white)](https://inhyeokkang.github.io)
[![Email](https://img.shields.io/badge/inhyeokkang@hallym.ac.kr-EA4335?style=flat-square&logo=gmail&logoColor=white)](mailto:inhyeokkang@hallym.ac.kr)

**7** peer-reviewed papers · **4** patents filed · **Best Conference Paper Award**, ICKII 2025

</div>

---

## What I do

Wireless networks have a hard problem: guaranteeing that a packet arrives *on time*,
not just eventually. My research is on scheduling the guaranteed time slots that make
that possible — in sensor networks (IEEE 802.15.4 DSME), in vehicles (TSN), and under
energy constraints (wireless power transfer).

I don't stop at the paper. Every result below came with a testbed I had to build,
debug, and run — Raspberry Pi nodes, BLE scanners, MySQL logging, PyTorch models.
That habit is why my project work looks the way it does.

## Research

### Publications

| Year | Venue | Title |
|:---:|---|---|
| 2025 | **ICKII** | Temporary Resource Allocation for Event-driven Traffic in IEEE 802.15.4 DSME &nbsp;🏆 |
| 2025 | **ICKII** | Delay-Compensated Time-Aware Shaper for Automotive Time-Sensitive Networks |
| 2025 | **KICS** | IEEE 802.15.4 DSME 네트워크를 위한 Multi-superframe Order 설정 연구 |
| 2025 | **DCS** | 채널 상태 정보 기반 무자각 환자 행동 모니터링 시스템에 관한 연구 &nbsp;🥈 |
| 2025 | **DCS** | 사물인터넷 환경에서 부하 경감을 위한 그룹 토픽 기반 MQTT 메시지 통합 기법에 관한 연구 &nbsp;🥉 |
| 2024 | **IEEE e-Science** | Traffic-aware GTS Allocation Interval Determination for IEEE 802.15.4 DSME Networks |
| 2024 | **DCS** | IEEE 802.15.4 DSME 네트워크에서 결정적 종단 간 지연을 위한 프레임 분할 기반 자원 할당 기법 연구 |

<sub>Full list and PDFs on [Google Scholar](https://scholar.google.com/citations?user=L06PgGIAAAAJ&hl=ko)</sub>

### Patents

Four applications filed with KIPO in 2024. All concern GTS allocation in IEEE 802.15.4 DSME networks.

| Application | Subject |
|---|---|
| `10-2024-0133122` | GTS allocation driven by per-node allocation information |
| `10-2024-0133121` | GTS allocation interval set by traffic load |
| `10-2024-0089067` | Additional GTS for wireless power transfer, based on estimated residual energy |
| `10-2024-0089066` | GTS for wireless power transfer, based on projected consumption over a multi-superframe |

### Awards

- **Best Conference Paper Award** — 8th International Conference on Knowledge Innovation and Invention, 2025
- **Silver Prize**, Undergraduate Paper Competition — Korea Digital Contents Society Summer Conference, 2025
- **Bronze Prize**, Undergraduate Paper Competition — Korea Digital Contents Society Summer Conference, 2025
- **SW Capstone Design Award** — Hallym University

## Projects

### [LocalFile AI](https://github.com/localfileai/localfile-ai) · 2026

A desktop app that searches and organizes your documents **without sending them anywhere**.
Ollama + ChromaDB, all local. I own the AI/DB track: dataset design, model selection, RAG, data contracts.

The finding that shaped the architecture: on the same model and the same 30-sample set,
telling the prompt how the user already organizes files moved accuracy from
**20.0% → 70.0%**. Retrieval quality, not model size, is the ceiling.

Before that I had to throw out a week of results — the synthetic dataset assigned labels
at random, so a model reading the document perfectly would still cap at 17.0% accuracy.
[The write-up is here](https://github.com/localfileai/localfile-ai/blob/main/docs/decisions/0002-model-selection.md).

`Python` `Ollama` `ChromaDB` `FastAPI` `Pydantic`

### [Capstone Design](https://github.com/InhyeokKang/Capstone-Design) · 2023

Pedestrian warning-light control that reacts before anyone presses a button.
BLE beacons report RSSI to a Raspberry Pi; an RNN estimates distance and crowd density;
the LED changes blink rate and color accordingly, and a mobile app relays it to drivers.

I built the ML side — RSSI collection, median filtering, the PyTorch model, and the
real-time inference loop driving the LEDs.

`PyTorch` `Raspberry Pi` `BLE` `MySQL` `NumPy` `Pandas`

### [inhyeokkang.github.io](https://inhyeokkang.github.io)

Academic site — publications, patents, CV.

`HTML` `SCSS` `JavaScript`

## Stack

**Languages** &nbsp;
![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Java](https://img.shields.io/badge/Java-007396?style=flat-square&logo=openjdk&logoColor=white)

**ML** &nbsp;
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=flat-square&logo=numpy&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat-square&logo=pandas&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-F37626?style=flat-square&logo=jupyter&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-000000?style=flat-square&logo=ollama&logoColor=white)

**Backend** &nbsp;
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=flat-square&logo=pydantic&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-4479A1?style=flat-square&logo=mysql&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6F00?style=flat-square)

**Networks & Embedded** &nbsp;
![Raspberry Pi](https://img.shields.io/badge/Raspberry_Pi-A22846?style=flat-square&logo=raspberrypi&logoColor=white)
![BLE](https://img.shields.io/badge/BLE-0082FC?style=flat-square&logo=bluetooth&logoColor=white)
![IEEE 802.15.4 DSME](https://img.shields.io/badge/IEEE_802.15.4_DSME-4A5568?style=flat-square)
![TSN](https://img.shields.io/badge/TSN-4A5568?style=flat-square)
![MQTT](https://img.shields.io/badge/MQTT-660066?style=flat-square)

**Tools** &nbsp;
![Git](https://img.shields.io/badge/Git-F05032?style=flat-square&logo=git&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-FCC624?style=flat-square&logo=linux&logoColor=black)

## Currently

- Ph.D. research on resource allocation in IEEE 802.15.4 DSME networks
- Building [LocalFile AI](https://github.com/localfileai/localfile-ai) — week 2 of a 4-week MVP
- **Open to industry roles.** Reach me at [inhyeokkang@hallym.ac.kr](mailto:inhyeokkang@hallym.ac.kr)

<!-- TODO: 졸업 예정 시기를 아신다면 "Graduating <시기>" 한 줄을 위에 추가하세요.
     채용 담당자가 가장 먼저 확인하는 정보입니다. -->
