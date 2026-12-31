---
title: "Understanding 144.390 MHz APRS Packet Structure on Balloon Missions"
slug: "understanding-144-390-mhz-aprs-packet-structure"
publish_date: "2027-01-09"
hub: "stem"
related: ["getting-started-amateur-radio-balloon-tracking", "altitude-switched-aprs-paths-protect-vhf-channels", "/ham-radio-hub.html", "/aprs-flight-tracking-and-amateur-radio-telemetry-guide.html"]
tags: ["ham radio", "aprs", "telemetry", "eiarc", "vhf"]
description: "Decoding callsigns, SSIDs, altitude extensions, and compact telemetry comments transmitted from our onboard flight computer system."
hero_image: "/media/launch-reel/launch-neck-fitting.webp"
hero_caption: "Close look at balloon neck rigging used in Aerostratospheric Academy workshops"
read_time: "9 min read"
og_motif: "radio"
is_stem: true
---

## Operational Overview

Reliable radio telemetry turns a high altitude balloon from a blind ascent into a live atmospheric observatory. Across our [Ham Radio and APRS Hub](/ham-radio-hub.html), Aerostratospheric documents practical VHF packet tracking on 144.390 MHz in North America, 144.800 MHz in Europe, and 145.175 MHz in Australia. Decoding callsigns, SSIDs, altitude extensions, and compact telemetry comments transmitted from our onboard flight computer system.

## Engineering and Scientific Context

From 30 kilometers altitude, a compact VHF transmitter reaches volunteer internet gateways hundreds of kilometers away while carrying compact status strings from our onboard flight computer system. Anyone can receive and decode packets without a license, while transmitting requires an amateur radio license and callsign. For friendly, beginner focused guidance on getting started in ham radio and earning your license, visit the Eastern Illinois Amateur Radio Club at [eiarc.org/get-licensed.html](https://eiarc.org/get-licensed.html). You can also model link margin with our [RF Link Budget Calculator](/rf-link-budget-calculator.html) and follow orbital passes on [traffic.html](/traffic.html).

## Key Takeaways for Researchers and Teams

- Clean band etiquette: altitude switched paths drop WIDE hops above 1,500 meters.
- Airborne GNSS readiness: receivers configured for Airborne 1G dynamic mode above 18 kilometers.
- Self contained chase gear: offline Direwolf and RTL-SDR reception in zero signal counties.
- Getting licensed: beginner ham radio study resources at [eiarc.org/get-licensed.html](https://eiarc.org/get-licensed.html).

## Frequently Asked Questions

### Do I need a ham radio license to listen to balloon APRS packets?
No license is needed to receive and decode APRS telemetry on the ground. Transmitting from a balloon requires an amateur radio license; visit [eiarc.org/get-licensed.html](https://eiarc.org/get-licensed.html) to get started.

### Why should balloon trackers stop using WIDE1-1 at high altitude?
Above 1,500 meters a VHF signal reaches hundreds of kilometers directly, so triggering regional digipeaters causes unnecessary packet collisions.
