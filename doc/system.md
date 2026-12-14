```mermaid
flowchart TD
    subgraph 競技準備
        A[地上準備]
        B[空中待機]
    end
    subgraph 競技
        C[投下]
        C_{投下検知}
        D[軟着陸]
        subgraph 探索
            E[走行]
            F[自己位置推定]
            G[カメラによる検出]
            H[マッピング]
            I[誘導]
            I_{カラーコーン検出}
        end
        subgraph 接近
            J[誘導]
            K[カメラによる検出]
            K_{ゴール検知}
        end
        L[ゴール]
    end

A --> B
B --> C
C --> C_
C_ --False--> C_
C_ --True--> D
D --> E
E --> F
F --> G
G --> H
H --> I
I --> I_
I_ --False--> E
I_ --True--> J
J --> K
K --> K_
K_ --False --> J
K_ --True --> L
```