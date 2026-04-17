# Mermaid 架构图绘制规范

所有架构图使用 Mermaid 代码块，遵循以下规范。

---

## 1. 系统上下文图（C4 Context）

用于展示系统与外部用户、外部系统的关系。

```mermaid
graph TB
    subgraph 外部用户
        U1[普通用户<br/>Web/Mobile]
        U2[管理员<br/>后台]
    end

    subgraph 核心系统
        SYS[系统名称<br/>核心职责描述]
    end

    subgraph 外部系统
        EXT1[外部系统A<br/>用途说明]
        EXT2[外部系统B<br/>用途说明]
    end

    U1 -->|操作描述| SYS
    U2 -->|管理操作| SYS
    SYS -->|调用说明| EXT1
    SYS -->|数据同步| EXT2

    style SYS fill:#1168bd,color:#fff
    style U1 fill:#08427b,color:#fff
    style U2 fill:#08427b,color:#fff
    style EXT1 fill:#999,color:#fff
    style EXT2 fill:#999,color:#fff
```

**规范**：
- 核心系统用蓝色 `#1168bd`
- 用户/角色用深蓝 `#08427b`
- 外部系统用灰色 `#999`
- 箭头上标注交互说明

---

## 2. 容器图（C4 Container）

用于展示系统内部的主要容器（服务、数据库、前端应用等）。

```mermaid
graph TB
    subgraph 前端层
        WEB[Web 应用<br/>Vue 3 / React]
        MOBILE[移动端<br/>iOS / Android]
    end

    subgraph 后端服务层
        API[API 网关<br/>Nginx / Kong]
        SVC1[服务A<br/>Python FastAPI]
        SVC2[服务B<br/>Node.js]
    end

    subgraph 数据层
        DB[(主数据库<br/>PostgreSQL)]
        CACHE[(缓存<br/>Redis)]
        MQ[消息队列<br/>Kafka]
    end

    WEB -->|HTTPS REST| API
    MOBILE -->|HTTPS REST| API
    API --> SVC1
    API --> SVC2
    SVC1 --> DB
    SVC1 --> CACHE
    SVC2 --> MQ
    MQ --> SVC1

    style API fill:#1168bd,color:#fff
    style DB fill:#f5a623,color:#fff
    style CACHE fill:#f5a623,color:#fff
    style MQ fill:#f5a623,color:#fff
```

**规范**：
- 服务/应用用蓝色
- 数据存储用橙色 `#f5a623`
- 消息队列用橙色
- 标注技术栈

---

## 3. 组件图（Component Diagram）

用于展示单个服务内部的模块划分。

```mermaid
graph LR
    subgraph API服务内部
        ROUTER[路由层<br/>FastAPI Router]
        AUTH[认证中间件<br/>JWT Validator]
        HANDLER[业务处理层<br/>Service Handler]
        REPO[数据访问层<br/>Repository]
        MODEL[数据模型<br/>SQLModel]
    end

    REQ([外部请求]) --> ROUTER
    ROUTER --> AUTH
    AUTH --> HANDLER
    HANDLER --> REPO
    REPO --> MODEL
    MODEL --> DB[(数据库)]

    style ROUTER fill:#dae8fc
    style AUTH fill:#ffe6cc
    style HANDLER fill:#d5e8d4
    style REPO fill:#e1d5e7
```

---

## 4. 序列图（Sequence Diagram）

用于展示核心业务流程的时序交互。

```mermaid
sequenceDiagram
    autonumber
    actor 用户
    participant 前端 as 前端应用
    participant 网关 as API 网关
    participant 服务 as 业务服务
    participant 缓存 as Redis
    participant 数据库 as PostgreSQL

    用户->>前端: 发起请求
    前端->>网关: HTTP POST /api/xxx
    网关->>网关: 鉴权验证
    网关->>服务: 转发请求

    服务->>缓存: 查询缓存
    alt 缓存命中
        缓存-->>服务: 返回缓存数据
    else 缓存未命中
        服务->>数据库: 查询数据
        数据库-->>服务: 返回数据
        服务->>缓存: 写入缓存
    end

    服务-->>网关: 返回结果
    网关-->>前端: HTTP 200 响应
    前端-->>用户: 展示结果
```

**规范**：
- 使用 `autonumber` 自动编号
- 用 `actor` 标注真实用户
- 用 `alt/else` 展示分支逻辑
- 关键步骤加注释

---

## 5. 数据模型图（ER Diagram）

用于展示核心数据实体关系。

```mermaid
erDiagram
    USER {
        bigint id PK
        string username
        string email
        string password_hash
        datetime created_at
    }

    ORDER {
        bigint id PK
        bigint user_id FK
        string status
        decimal total_amount
        datetime created_at
    }

    ORDER_ITEM {
        bigint id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        decimal unit_price
    }

    PRODUCT {
        bigint id PK
        string name
        decimal price
        int stock
    }

    USER ||--o{ ORDER : "下单"
    ORDER ||--|{ ORDER_ITEM : "包含"
    PRODUCT ||--o{ ORDER_ITEM : "被购买"
```

**规范**：
- 标注 PK/FK
- 关系线使用标准 ERD 符号
- 字段包含类型

---

## 6. 部署架构图（Deployment）

用于展示系统的部署拓扑。

```mermaid
graph TB
    subgraph 公网
        CDN[CDN<br/>静态资源加速]
        LB[负载均衡<br/>Nginx/ALB]
    end

    subgraph 应用层 K8s集群
        subgraph 前端Pod
            FE1[前端实例1]
            FE2[前端实例2]
        end
        subgraph 后端Pod
            BE1[后端实例1]
            BE2[后端实例2]
            BE3[后端实例3]
        end
    end

    subgraph 数据层
        subgraph 数据库集群
            DB_M[(主库<br/>PostgreSQL)]
            DB_S[(从库<br/>只读)]
        end
        REDIS[(Redis Cluster<br/>缓存)]
    end

    subgraph 监控
        PROM[Prometheus]
        GRAF[Grafana]
    end

    CDN --> LB
    LB --> FE1
    LB --> FE2
    LB --> BE1
    LB --> BE2
    LB --> BE3
    BE1 --> DB_M
    BE2 --> DB_M
    BE3 --> DB_M
    DB_M -.->|主从同步| DB_S
    BE1 --> REDIS
    BE2 --> REDIS

    style DB_M fill:#f5a623,color:#fff
    style DB_S fill:#f5a623,color:#fff
    style REDIS fill:#f5a623,color:#fff
```

---

## 7. Agent Loop 流程图

用于展示 AI Agent 的核心执行循环，包括意图识别、规划、工具调用、观察、反思等环节。

```mermaid
flowchart TD
    INPUT([用户输入 / 触发事件]) --> INTENT[意图识别\n分类 + 置信度评估]
    INTENT --> CONF{置信度\n是否达标?}
    CONF -->|否| CLARIFY[澄清追问\n返回用户]
    CLARIFY --> INPUT
    CONF -->|是| PLAN[任务规划\n分解子任务]

    PLAN --> LOOP_START{循环开始\n选择下一步}
    LOOP_START --> TOOL_NEED{需要\n工具调用?}

    TOOL_NEED -->|是| TOOL[工具执行\n搜索/计算/API调用]
    TOOL --> OBS[观察结果\n解析工具返回]
    OBS --> REFLECT{目标\n是否达成?}

    TOOL_NEED -->|否| GEN[生成回复\n基于上下文]

    REFLECT -->|否，继续| LOOP_START
    REFLECT -->|需要人工| HITL[Human-in-the-loop\n等待人工确认]
    HITL --> LOOP_START
    REFLECT -->|是| GEN

    GEN --> MEM[更新记忆\n短期/长期存储]
    MEM --> OUTPUT([输出结果])

    style INPUT fill:#08427b,color:#fff
    style OUTPUT fill:#08427b,color:#fff
    style INTENT fill:#1168bd,color:#fff
    style PLAN fill:#1168bd,color:#fff
    style GEN fill:#1168bd,color:#fff
    style TOOL fill:#d5e8d4,stroke:#82b366
    style OBS fill:#d5e8d4,stroke:#82b366
    style HITL fill:#ffe6cc,stroke:#d6b656
    style MEM fill:#e1d5e7,stroke:#9673a6
    style CLARIFY fill:#fff2cc,stroke:#d6b656
```

**规范**：
- 用绿色系表示工具执行相关节点
- 用橙色系表示 Human-in-the-loop 节点（需要人工介入）
- 用紫色系表示记忆/状态节点
- 用黄色系表示异常/澄清路径
- 必须标注循环终止条件

---

## 8. RAG 知识流转图

用于展示 RAG（检索增强生成）系统的知识处理和查询流程。

```mermaid
flowchart LR
    subgraph 知识入库流程
        DOC[原始文档\nPDF/Word/网页] --> PARSE[文档解析\n格式提取]
        PARSE --> CHUNK[文本分块\nChunk策略]
        CHUNK --> EMBED[向量化\nEmbedding模型]
        EMBED --> VSTORE[(向量数据库\nChroma/Pinecone)]
        CHUNK --> META[(元数据存储\n标题/来源/时间)]
    end

    subgraph 查询检索流程
        QUERY([用户问题]) --> QEMBED[问题向量化]
        QEMBED --> SEARCH[相似度检索\nTop-K]
        SEARCH --> VSTORE
        SEARCH --> RERANK[重排序\n相关性过滤]
        RERANK --> CONTEXT[构建上下文\nPrompt组装]
        CONTEXT --> LLM[大模型生成\n带引用来源]
        LLM --> ANSWER([最终回答])
    end

    style VSTORE fill:#f5a623,color:#fff
    style META fill:#f5a623,color:#fff
    style LLM fill:#1168bd,color:#fff
    style QUERY fill:#08427b,color:#fff
    style ANSWER fill:#08427b,color:#fff
```

---

## 通用规范

1. **图表标题**：每张图前加 `### 图名` 标题，图后加一段说明文字
2. **复杂度控制**：单张图节点不超过 15 个，超过则拆分为多张
3. **颜色语义**：
   - 蓝色系：用户/前端/核心服务/LLM
   - 橙色系：数据存储
   - 绿色系：工具执行/外部集成
   - 紫色系：记忆/状态管理
   - 橙黄色系：Human-in-the-loop/异常路径
   - 灰色系：基础设施/外部系统
4. **标注完整**：每个节点标注名称和技术栈，每条边标注交互说明
5. **方向一致**：同一文档中尽量保持图的方向一致（推荐 TB 或 LR）
