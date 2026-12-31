---
title: "Connecting NASA GLOBE Protocol Observations to Open Data Repositories"
slug: "connecting-nasa-globe-observations-open-data"
publish_date: "2027-02-11"
hub: "data"
related: ["quality-assurance-missing-values-uogw-time-series", "exploring-open-atmospheric-datasets-xdatahub-xplorer", "/uogw.html", "/msds-data-hub.html"]
tags: ["uogw", "open data", "hugging face", "doi", "atmospheric science"]
description: "How Aerostratospheric aligns citizen science observations under GLOBE registration GO-4VW9B with open atmospheric archives and live sky tracking."
hero_image: "/media/launch-reel/launch-blue-payload.webp"
hero_caption: "Scientific telemetry housing carrying our onboard flight computer system"
read_time: "7 min read"
og_motif: "chart"
is_stem: false
---

## Operational Overview

Open atmospheric science depends on transparent, versioned datasets that anyone on Earth can download, verify, and cite. Aerostratospheric maintains Unified Open Global Weather (UOGW) on Hugging Face at `aerostratospheric/uogw` with persistent academic DOI `10.57967/hf/10335` under a CC BY 4.0 license. How Aerostratospheric aligns citizen science observations under GLOBE registration GO-4VW9B with open atmospheric archives and live sky tracking.

## Engineering and Scientific Context

UOGW unifies continuous ground weather observations from Casey, Illinois (39.2992 N, 87.9925 W, elevation 200 meters), hourly fixed radiation station series, and vertical high altitude balloon telemetry from missions such as Project Bloom. Aerostratospheric also participates in NASA GLOBE citizen science under registration `GO-4VW9B` and pairs sky observations with our live [ISS and aircraft traffic viewer](/traffic.html). Developers can query the machine readable catalog through [API documentation](/api.html) or browse directly in [xDataHub](/msds-data-hub.html).

## Key Takeaways for Researchers and Teams

- Repository and DOI: Hugging Face `aerostratospheric/uogw`, citable as DOI `10.57967/hf/10335`.
- Open license: CC BY 4.0 with clear attribution to Aerostratospheric.
- Multi layer coverage: surface meteorology, fixed station radiation, and stratospheric flight profiles.
- Global usability: clean JSON and CSV formats designed for universities, schools, and independent analysts.

## Frequently Asked Questions

### What license governs the Unified Open Global Weather dataset?
UOGW is published under Creative Commons Attribution 4.0 (CC BY 4.0), allowing free research, classroom, and software use with attribution to Aerostratospheric.

### How should I cite UOGW in a research paper?
Cite Aerostratospheric Unified Open Global Weather (UOGW) with persistent identifier DOI 10.57967/hf/10335 and the dataset version from [uogw.html](/uogw.html).
