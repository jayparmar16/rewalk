# Re-Walk

- **PCA:** an engineer's report on the condition of a building.

## 1. The big picture

You give the tool a report and a folder of photos. You get back a web report.

```mermaid
flowchart LR
    A["PCA report<br/>(PDF)"] --> C["Re-Walk tool"]
    B["Folder of<br/>new photos"] --> C
    C --> D["Web report"]
    class A,B inp
    class D good
```

## 2. What the web report shows

One entry for each image being replaced. It also lists set-aside photos, unmatched photos, and report photos with no new photo.

```mermaid
flowchart LR
    A["Page in<br/>the PDF"] --> B["Old<br/>image"] --> C["New<br/>image"] --> D["Verdict<br/>and reason"]
    class D good
```

## 3. Inside the tool

```mermaid
flowchart TD
    A["PCA report"] --> C["Find each photo,<br/>its page and its item"]
    B["New photos"] --> D["Keep photos dated<br/>after the report"]
    C --> E["Match new photos<br/>to report photos"]
    D --> E
    E --> F["Keep the newest match"]
    F --> G["Compare old and new"]
    G --> H["Web report"]
    class A,B inp
    class H good
```

## 4. What happens to each new photo

The gray boxes are listed in the web report.

```mermaid
flowchart TD
    A["New photo"] --> B{{"Has a stored date?"}}
    B -- No --> X1["Needs a date"]
    B -- Yes --> C{{"Newer than the report?"}}
    C -- No --> X2["Older than report"]
    C -- Yes --> D{{"Matches a report photo?"}}
    D -- No --> X3["No match"]
    D -- Yes --> E{{"Newest for that report photo?"}}
    E -- No --> X4["Newer photo found"]
    E -- Yes --> F["Replaces the report photo<br/>and gets a verdict"]
    class A inp
    class B,C,D,E dec
    class X1,X2,X3,X4 aside
    class F good
```

## 5. How a verdict is made

The AI gives one of four answers, with a one-line reason.

```mermaid
flowchart LR
    A["Old photo"] --> C["AI compares<br/>the two photos"]
    B["New photo"] --> C
    C --> S["Same"]
    C --> W["Worse"]
    C --> R["Repaired"]
    C --> T["Can't tell"]
    class A,B inp
    class S,W,R,T good
```

## 6. Test 1, step 1: which model finds the right photo?

CLIP is the baseline the proposal names. All three are free and run on a laptop.

```mermaid
flowchart TD
    A["Test photos and answer key"] --> B["CLIP<br/>(baseline)"]
    A --> C["DINOv2"]
    A --> D["MegaLoc"]
    B --> E["Count correct matches"]
    C --> E
    D --> E
    E --> F["Best one becomes the matcher"]
    class A inp
    class F good
```

## 7. Test 1, step 2: do we need a VLM for the final pick?

LightGlue checks for the same spot by lining up points like window corners. Good enough means at least 90% right on our new Meridian photos, and no more than 5 points behind the VLM.

```mermaid
flowchart TD
    A["Top 5 photos from the matcher"] --> B["Its first choice"]
    A --> C["LightGlue checks<br/>matching points"]
    A --> D["A VLM chooses"]
    B --> E["Count correct matches"]
    C --> E
    D --> E
    E --> F{{"Is a free option good enough?"}}
    F -- Yes --> G["Match without a VLM"]
    F -- No --> H["VLM picks from the top 5"]
    class A inp
    class F dec
    class G,H good
```

## 8. Test 2: how well does the whole tool work?

All three models get the same photos.

```mermaid
flowchart TD
    A["Test photos and answer key"] --> B["GPT on Azure"]
    A --> C["Claude"]
    A --> D["Qwen"]
    B --> E["Run each one 3 times"]
    C --> E
    D --> E
    E --> F["Right match?<br/>Right verdict?<br/>Same answer every run?<br/>Noticed a wrong photo?<br/>Cost and time per item?"]
    class A inp
    class F good
```
