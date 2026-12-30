# Beyblade X Deck Scout

Beyblade X Deck Scout helps players build three-Bey decks from the parts they
own and explore builds reported at tournaments. It is an app for players
who want to compare their collection with tournament evidence and understand
the reasoning behind a recommendation.

## Live app and interactive demo

**[Open Deck Scout](https://deck-scout.onrender.com/)** to try the live app.
The service may take a moment to wake up after a period of inactivity.

To take a quick tour as a guest:

1. In the Builder, add the parts you own or import a CSV with your inventory.
2. Request lineups to see three-Bey decks that fit your parts, along with their
   tournament evidence.
3. Open **Blade Meta** to compare reported Blades, or **Combo Finder** to search
   complete builds. Select a Blade to see its details and source citations.

Guest inventory is saved in the browser on your device. You can also run the
app locally using the instructions below.

### Visual walkthrough

These screenshots use a synthetic collection and test tournament reports;
the live app uses its own catalog and evidence.

**1. Add your parts.** Set quantities in the inventory or import a CSV.

![Inventory with synthetic parts and the lineup builder](readme-assets/demo-inventory.png)

**2. Rank your lineups.** See compatible three-Bey decks and the evidence for
each build.

![A ranked three-Bey lineup generated from synthetic parts](readme-assets/demo-lineups.png)

**3. Explore tournament reports.** Compare Blades in Blade Meta and search
complete reported builds in Combo Finder.

![Blade Meta rankings with synthetic tournament reports](readme-assets/demo-meta.png)

![Combo Finder showing a synthetic reported build](readme-assets/demo-finder.png)

## What you can do

- **Build a deck.** Enter your parts and quantities or import a CSV. The
  Builder finds lineups that fit your inventory and the supported assembly
  rules, including conventional, integrated, CX, CX Expand and confirmed
  Simple parts.
- **Explore the meta.** Compare Blades by reporting frequency and event support,
  search reported builds by part, and open Blade Details for specs, aliases,
  build breakdowns and trends.
- **Inspect the evidence.** Follow source and stage citations, see reported
  placements and check which parts of a build you own.

Recommendations prioritize the number of exact builds reported in eligible
tournaments, then their support across distinct events. The optimizer considers
the three Beys together and checks part identities and owned quantities.
Tournament reports show what finishers used, not a build's battle win rate.

## How it works

The browser stores inventory quantities locally and sends them to the FastAPI
application when you request recommendations. The application reads the catalog
and reviewed tournament evidence from PostgreSQL, checks supported assemblies
and ranks valid decks. Explorer queries the same evidence and returns source
citations. Tournament reports are captured and reviewed locally before a
separate import updates the database.

```mermaid
flowchart LR
    Player[Player] --> UI[Browser · Builder and Explorer]
    UI -->|Inventory and requests| API[FastAPI application]
    API -->|Catalog and reports| DB[(PostgreSQL)]
    API --> Ranker[Deck optimizer and assembly rules]
    Ranker -->|Ranked decks and explanations| API
    API -->|Decks, trends and citations| UI
    WBO[WBO and other reviewed sources] --> Review[Local capture and review]
    Review -->|Reviewed import| DB
```

## Run locally

Install Docker Compose, copy `.env.example` to `.env` and replace the
password placeholder with a local alphanumeric password. Then run:

```sh
docker compose up --build
```

Open [Deck Scout](http://127.0.0.1:8000) and select **Load sample** to try a
draft preview. A fresh installation includes sample parts. Import a reviewed
WBO catalog to use the verified composition profile with matched parts.
Run `docker compose down` to stop the app. The database volume persists.

Your CSV needs an item, type and quantity:

```csv
Item,Type,Qty
Dran Sword,Blade,1
3-60,Ratchet,1
Flat,Bit,1
```

Inventory quantities are saved in your browser. Private captures and database
contents are kept outside Git.

The hosted guest Builder keeps inventory in the browser. CSV previews and
recommendation requests update shared rate-limit counters in PostgreSQL.
