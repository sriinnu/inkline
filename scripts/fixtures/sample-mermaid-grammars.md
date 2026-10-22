# Mermaid grammar coverage

One block per grammar the extractor reads beyond flowchart, sequence, state, ER, class, gantt and quadrant (those have their own fixtures). `scripts/verify-mermaid-import.py` checks the IR of each.

```mermaid
timeline LR
  title History
  section Early
    2002 : LinkedIn
    2004 : Facebook : Google
         : Gmail
  section Later
    2010 : Instagram
```

```mermaid
journey
  title My day
  section Go
    Make tea: 5: Me
    Commute: 2: Me, Cat
```

```mermaid
kanban
  Todo
    [Create docs]
    docs[Style guide review]@{ ticket: MC-1, assigned: 'knsv', priority: 'High' }
  id2[In progress]
    id3[Build parser]
```

```mermaid
sankey-beta
Agriculture,"Bio, conversion",124.7
"Bio, conversion",Losses,26.8
Agriculture,Losses,10
```

```mermaid
treemap
"Products"
    "Electronics"
        "Phones": 50
        "Laptops": 30
    "Books": 20
"Services": 15
```

```mermaid
radar-beta
  title Grades
  axis m["Math"], s["Science"], e["English"]
  curve a["Alice"]{85, 90, 80}, b["Bob"]{ s: 70, m: 75, e: 85 }
  max 100
```

```mermaid
xychart-beta horizontal
  title "Sales Revenue"
  x-axis [jan, feb, "mar x"]
  y-axis "Revenue (in $)" 4000 --> 11000
  bar [5000, 6000, 7500]
  line "trend" [5000, .98, -3.4]
```

```mermaid
mindmap
  root((mindmap))
    Origins
      Long history
      ::icon(fa fa-book)
      Popularisation
    Research
      id1[On effectiveness]
      id2)Cloud(
      id3))Bang((
```

```mermaid
C4Context
  title System Context
  Person(customer, "Banking Customer", "A customer of the bank's")
  Enterprise_Boundary(b0, "Bank") {
    System(banking, "Internet Banking", "Lets customers view")
    SystemDb_Ext(mainframe, "Mainframe", "Stores data")
    Container(api, "API", "Java, Spring", "Serves JSON", $tags="x")
  }
  Rel(customer, banking, "Uses", "HTTPS")
  BiRel(banking, mainframe, "Reads")
  Rel_Back(api, banking, "Calls")
  UpdateRelStyle(customer, banking, $textColor="red")
```

```mermaid
architecture-beta
  group api(cloud)[API]
  group inner(cloud)[Inner] in api
  service db(database)[Database] in api
  service server(server)[Server] in inner
  junction j1
  db:L -- R:server
  server{group}:B --> T:j1
  j1:L <-- R:db
```

```mermaid
pie showData title Pets
  "Dogs" : 386
  "Cats" : 85.5
```
