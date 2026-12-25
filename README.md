# Beyblade X Deck Scout

Beyblade X Deck Scout helps players build three-Bey decks from the parts they
own and explore builds reported at tournaments. It is a local app for players
who want to compare their collection with tournament evidence and understand
the reasoning behind a recommendation.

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

## More details

- [Assembly support](docs/ASSEMBLY-SUPPORT.md) and [Simple ratchet compatibility](docs/SIMPLE-RATCHETS.md)
- [Tournament report review and import](docs/TOURNAMENT-INGESTION.md)
- [Recommendation freeze and evaluation](docs/RECOMMENDATION-FREEZE.md)
- [Deployment plan](docs/DEPLOYMENT-PLAN.md)

The local app is available today. A hosted release with guest access and
private inventory sync is planned.
