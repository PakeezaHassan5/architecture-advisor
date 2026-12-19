"""Curated Architecture Knowledge Base with 10 grounded styles.

Every entry includes a literature source, review date, capability profile,
constraint compatibility profile, curated technology stacks, and component topology.
All visible text strictly avoids hyphens.
"""

CURATED_STYLES = [
    {
        "styleId": "modular_monolith",
        "styleName": "Modular Monolith",
        "shortTag": "Structured Single Deployable",
        "literatureSource": "Sam Newman, Monolith to Microservices (O'Reilly, 2019); Kamil Grzybek, Modular Monolith Architecture",
        "reviewDate": "October 2026",
        "summary": (
            "Organizes the application into cohesive, strongly encapsulated business modules "
            "with explicit interfaces inside one deployable unit. Delivers clean maintainability "
            "and strong transactional consistency without distributed network overhead."
        ),
        "capabilities": {
            "scalability": 3,
            "security": 4,
            "performance": 4,
            "maintainability": 5,
            "extensibility": 3,
            "simplicity": 4,
            "consistency": 5,
            "faultIsolation": 2,
        },
        "teamFit": {"small": 5, "medium": 5, "growing": 3, "large": 1},
        "budgetFit": {"low": 5, "moderate": 5, "high": 3},
        "skillFit": {"junior": 4, "intermediate": 5, "senior": 4},
        "trafficFit": {"steady": 5, "spiky": 3, "streaming": 2, "extreme_peak": 2, "batch": 3},
        "domainFit": {
            "General SaaS": 5,
            "Internal Business Tool": 4,
            "Ecommerce and Retail": 4,
            "Fintech and Banking": 4,
            "Healthcare and Compliance": 4,
            "Developer Platform and Extensions": 3,
            "Content Portal and Marketing": 3,
            "IoT and Telemetry": 2,
            "Data Analytics and Media": 2,
            "High Concurrency Ticketing and Gaming": 2,
        },
        "positiveKeywords": [
            "modular", "monolith", "mvp", "startup", "semester", "two students", "small team",
            "acid", "transaction", "clean boundaries", "single deployment", "moderate scale",
            "saas", "b2b", "advisor", "knowledge base", "limited budget", "extract later",
            "monolithic", "low operational overhead", "fast delivery"
        ],
        "negativeKeywords": [
            "modular monolith", "single deployable"
        ],
        "strengths": [
            "Clean domain boundaries make codebases easy to understand and test",
            "In process method calls avoid serialization and network latency",
            "ACID database transactions remain simple and reliable",
            "Single deployment pipeline keeps hosting and DevOps costs low"
        ],
        "weaknesses": [
            "Cannot scale individual hot modules independently at runtime",
            "A critical memory leak or crash affects the whole process",
            "Requires team discipline to prevent cross module coupling"
        ],
        "tradeoffs": {
            "scalability": "Moderate: horizontal replicas scale the whole app together",
            "latency": "Low: zero inter service network hops inside the process",
            "cost": "Low to Moderate: single hosting environment and database",
            "operations": "Low: one build, one deploy, and unified logging",
            "consistency": "Strong ACID transactions across module tables",
            "primaryRisk": "Boundary erosion if developers bypass module contracts"
        },
        "curatedStacks": [
            {
                "name": "Python Modular Web Stack",
                "frontend": "HTML5, CSS3, ES6 Modules or React",
                "backend": "Python 3.12 with FastAPI Modular Packages",
                "database": "PostgreSQL or SQLite with Repository Layer",
                "infra": "Single Cloud Container with Reverse Proxy",
                "rationale": "Fast iteration speed for small teams with clear package isolation"
            },
            {
                "name": "TypeScript Enterprise Core Stack",
                "frontend": "React with TypeScript",
                "backend": "NestJS Feature Modules",
                "database": "PostgreSQL with Prisma ORM",
                "infra": "Docker Single Host Deployment",
                "rationale": "Strong static typing enforces module contracts across growing teams"
            }
        ],
        "diagramNodes": [
            {"layer": "Client Tier", "nodes": ["Web Browser SPA", "Client Validator"]},
            {"layer": "Application Tier", "nodes": ["REST API Gateway", "Module A: Core Domain", "Module B: Orchestrator", "Module C: Grounding"]},
            {"layer": "Data Tier", "nodes": ["Shared Relational DB (Schema Isolated)"]}
        ]
    },
    {
        "styleId": "layered_architecture",
        "styleName": "Layered Architecture (N Tier)",
        "shortTag": "Classic Separation of Concerns",
        "literatureSource": "Mark Richards & Neal Ford, Fundamentals of Software Architecture (O'Reilly, 2020)",
        "reviewDate": "October 2026",
        "summary": (
            "Partitions software into horizontal technical layers such as Presentation, "
            "Business Logic, Persistence, and Database. Ideal for straightforward workflows, "
            "junior friendly onboarding, and rapid delivery under tight budgets."
        ),
        "capabilities": {
            "scalability": 2,
            "security": 4,
            "performance": 3,
            "maintainability": 3,
            "extensibility": 2,
            "simplicity": 5,
            "consistency": 5,
            "faultIsolation": 2,
        },
        "teamFit": {"small": 5, "medium": 4, "growing": 2, "large": 1},
        "budgetFit": {"low": 5, "moderate": 4, "high": 2},
        "skillFit": {"junior": 5, "intermediate": 4, "senior": 3},
        "trafficFit": {"steady": 5, "spiky": 2, "streaming": 1, "extreme_peak": 1, "batch": 3},
        "domainFit": {
            "Internal Business Tool": 5,
            "General SaaS": 4,
            "Content Portal and Marketing": 4,
            "Ecommerce and Retail": 3,
            "Healthcare and Compliance": 3,
            "Fintech and Banking": 3,
            "Developer Platform and Extensions": 2,
            "IoT and Telemetry": 1,
            "Data Analytics and Media": 2,
            "High Concurrency Ticketing and Gaming": 1,
        },
        "positiveKeywords": [
            "crud", "internal tool", "admin portal", "inventory", "hr system", "simple",
            "junior", "straightforward", "standard web app", "tight deadline", "forms",
            "reporting", "campus", "university", "low complexity", "fast onboarding"
        ],
        "negativeKeywords": [
            "layered", "n tier"
        ],
        "strengths": [
            "Universally understood pattern with minimal learning curve",
            "Very low setup time and simple debugging flow",
            "Natural fit for relational CRUD operations and strict ACID rules",
            "Predictable hosting costs on a single server"
        ],
        "weaknesses": [
            "Tends toward monolithic coupling as business rules grow",
            "Architecture sinkhole overhead when requests pass through empty layers",
            "Poor elasticity under extreme traffic spikes"
        ],
        "tradeoffs": {
            "scalability": "Limited: vertical scaling or coarse full app cloning",
            "latency": "Moderate: sequential layer traversal inside one tier",
            "cost": "Very Low: minimal infrastructure and zero distributed tooling",
            "operations": "Very Low: classic single artifact deployment",
            "consistency": "Strong ACID consistency via direct ORM transactions",
            "primaryRisk": "Big ball of mud if business logic leaks into controllers"
        },
        "curatedStacks": [
            {
                "name": "Rapid Relational Web Stack",
                "frontend": "Server Rendered Templates or React",
                "backend": "Django or Express REST Controllers",
                "database": "PostgreSQL or MySQL",
                "infra": "Single PaaS Instance",
                "rationale": "Shortest path from schema design to working business forms"
            },
            {
                "name": "Spring Enterprise CRUD Stack",
                "frontend": "Angular or React",
                "backend": "Java Spring Boot Layered Services",
                "database": "PostgreSQL",
                "infra": "Managed VM or Single Container",
                "rationale": "Mature conventions for internal corporate business workflows"
            }
        ],
        "diagramNodes": [
            {"layer": "Presentation Layer", "nodes": ["Web UI", "Form Controllers"]},
            {"layer": "Business Layer", "nodes": ["Domain Services", "Validation Rules"]},
            {"layer": "Persistence Layer", "nodes": ["Data Access Objects", "Relational Database"]}
        ]
    },
    {
        "styleId": "microservices",
        "styleName": "Microservices Architecture",
        "shortTag": "Independent Distributed Services",
        "literatureSource": "Sam Newman, Building Microservices, 2nd Edition (O'Reilly, 2021)",
        "reviewDate": "October 2026",
        "summary": (
            "Decomposes the system into small, independently deployable services aligned "
            "to business capabilities, each owning its own data store. Built for large "
            "multi squad organizations needing independent scaling and fault isolation."
        ),
        "capabilities": {
            "scalability": 5,
            "security": 4,
            "performance": 3,
            "maintainability": 4,
            "extensibility": 4,
            "simplicity": 1,
            "consistency": 2,
            "faultIsolation": 5,
        },
        "teamFit": {"small": 1, "medium": 2, "growing": 4, "large": 5},
        "budgetFit": {"low": 1, "moderate": 3, "high": 5},
        "skillFit": {"junior": 1, "intermediate": 3, "senior": 5},
        "trafficFit": {"steady": 4, "spiky": 4, "streaming": 4, "extreme_peak": 4, "batch": 3},
        "domainFit": {
            "Ecommerce and Retail": 5,
            "General SaaS": 4,
            "Fintech and Banking": 4,
            "IoT and Telemetry": 4,
            "High Concurrency Ticketing and Gaming": 4,
            "Healthcare and Compliance": 3,
            "Developer Platform and Extensions": 4,
            "Data Analytics and Media": 3,
            "Content Portal and Marketing": 2,
            "Internal Business Tool": 1,
        },
        "positiveKeywords": [
            "microservices", "multi squad", "multiple teams", "polyglot", "independent deployment",
            "deploy independently", "bounded context", "kubernetes", "enterprise scale",
            "fault isolation", "millions of users", "large organization", "20 engineers",
            "30 engineers", "50 engineers", "global marketplace", "autonomous squads"
        ],
        "negativeKeywords": [
            "microservices", "kubernetes", "distributed complexity", "service mesh", "over engineering"
        ],
        "strengths": [
            "Each squad deploys, scales, and selects tech stacks independently",
            "Strong fault isolation contains failures inside single services",
            "Elastic horizontal scaling per bottleneck service"
        ],
        "weaknesses": [
            "Heavy operational tax requiring orchestration, tracing, and service discovery",
            "Distributed transactions force complex Saga patterns and eventual consistency",
            "Severely slows down small teams under tight budgets or timelines"
        ],
        "tradeoffs": {
            "scalability": "Very High: granular per service autoscaling",
            "latency": "Moderate: inter service RPC and serialization overhead",
            "cost": "High: container orchestration, observability, and DevOps staffing",
            "operations": "High: distributed tracing, CI/CD per service, network policies",
            "consistency": "Eventual consistency across service databases",
            "primaryRisk": "Distributed monolith failure when service boundaries are wrong"
        },
        "curatedStacks": [
            {
                "name": "Cloud Native Polyglot Stack",
                "frontend": "React Micro Frontends or Next.js",
                "backend": "Go and Node.js Services over gRPC and REST",
                "database": "Per Service PostgreSQL and MongoDB",
                "infra": "Kubernetes with API Gateway and OpenTelemetry",
                "rationale": "Industry standard for multi team independent deployment pipelines"
            },
            {
                "name": "Spring Cloud Enterprise Stack",
                "frontend": "Angular or React",
                "backend": "Java Spring Boot Services",
                "database": "PostgreSQL per Bounded Context with Redis",
                "infra": "Managed Kubernetes and RabbitMQ",
                "rationale": "Robust service governance for large regulated enterprises"
            }
        ],
        "diagramNodes": [
            {"layer": "Edge", "nodes": ["API Gateway", "Auth Service"]},
            {"layer": "Services Mesh", "nodes": ["Orders Service", "Catalog Service", "Billing Service"]},
            {"layer": "Isolated Data", "nodes": ["Orders DB", "Catalog DB", "Billing DB"]}
        ]
    },
    {
        "styleId": "event_driven",
        "styleName": "Event Driven Architecture",
        "shortTag": "Asynchronous Decoupled Streams",
        "literatureSource": "Mark Richards & Neal Ford, Fundamentals of Software Architecture (O'Reilly, 2020); Martin Fowler, Event Driven Architecture",
        "reviewDate": "October 2026",
        "summary": (
            "Coordinates system behavior through asynchronous event production, routing, "
            "and consumption via message brokers. Excels at high throughput ingestion, "
            "loose temporal coupling, and reactive real time workflows."
        ),
        "capabilities": {
            "scalability": 5,
            "security": 3,
            "performance": 4,
            "maintainability": 3,
            "extensibility": 5,
            "simplicity": 2,
            "consistency": 2,
            "faultIsolation": 5,
        },
        "teamFit": {"small": 2, "medium": 4, "growing": 5, "large": 5},
        "budgetFit": {"low": 2, "moderate": 4, "high": 5},
        "skillFit": {"junior": 1, "intermediate": 4, "senior": 5},
        "trafficFit": {"steady": 3, "spiky": 5, "streaming": 5, "extreme_peak": 4, "batch": 4},
        "domainFit": {
            "IoT and Telemetry": 5,
            "Data Analytics and Media": 4,
            "Ecommerce and Retail": 4,
            "Fintech and Banking": 4,
            "High Concurrency Ticketing and Gaming": 4,
            "Developer Platform and Extensions": 3,
            "General SaaS": 3,
            "Healthcare and Compliance": 3,
            "Internal Business Tool": 2,
            "Content Portal and Marketing": 1,
        },
        "positiveKeywords": [
            "event driven", "kafka", "rabbitmq", "pub sub", "iot", "telemetry", "sensor",
            "streaming", "real time", "asynchronous", "async", "notifications", "webhooks",
            "decoupled", "high throughput", "event sourcing", "alerting", "queue", "broker"
        ],
        "negativeKeywords": [
            "eventual consistency", "message broker", "asynchronous complexity"
        ],
        "strengths": [
            "Absorbs massive traffic bursts gracefully using broker buffering",
            "New downstream consumers subscribe without modifying producers",
            "Natural audit trail when events are persisted in durable logs"
        ],
        "weaknesses": [
            "Debugging distributed asynchronous flows requires correlation tracing",
            "Eventual consistency complicates immediate read after write UX",
            "Dead letter queues, idempotency, and schema evolution add complexity"
        ],
        "tradeoffs": {
            "scalability": "Very High: consumers scale horizontally by partition",
            "latency": "High throughput ingestion; asynchronous end to end propagation",
            "cost": "Moderate to High: managed Kafka or broker cluster infrastructure",
            "operations": "Moderate to High: consumer lag monitoring and replay tooling",
            "consistency": "Eventual consistency across decoupled consumers",
            "primaryRisk": "Duplicate or out of order event processing bugs"
        },
        "curatedStacks": [
            {
                "name": "Kafka Real Time Streaming Stack",
                "frontend": "React with WebSocket Live Updates",
                "backend": "Node.js or Go Event Producers and Consumers",
                "database": "PostgreSQL and TimescaleDB",
                "infra": "Apache Kafka and Redis",
                "rationale": "High throughput durable event log for telemetry and live streams"
            },
            {
                "name": "Python Async Worker Stack",
                "frontend": "React Dashboard",
                "backend": "FastAPI with Celery or NATS Workers",
                "database": "PostgreSQL",
                "infra": "RabbitMQ or NATS JetStream",
                "rationale": "Clean asynchronous task distribution with lower broker overhead"
            }
        ],
        "diagramNodes": [
            {"layer": "Producers", "nodes": ["Ingest Gateway", "IoT / App Events"]},
            {"layer": "Event Backbone", "nodes": ["Durable Message Broker (Topics)"]},
            {"layer": "Consumers", "nodes": ["Alert Worker", "Analytics Sink", "Audit Store"]}
        ]
    },
    {
        "styleId": "serverless",
        "styleName": "Serverless Architecture (FaaS)",
        "shortTag": "Zero Ops Event Functions",
        "literatureSource": "Paul Johnston & Peter Sbarski, Serverless Architectures on AWS (Manning, 2017); CNCF Serverless Whitepaper",
        "reviewDate": "October 2026",
        "summary": (
            "Executes stateless business functions on demand using cloud managed "
            "compute and managed backend services. Minimizes idle infrastructure cost "
            "and eliminates server patching for spiky or bursty workloads."
        ),
        "capabilities": {
            "scalability": 4,
            "security": 3,
            "performance": 2,
            "maintainability": 3,
            "extensibility": 4,
            "simplicity": 4,
            "consistency": 3,
            "faultIsolation": 4,
        },
        "teamFit": {"small": 5, "medium": 4, "growing": 3, "large": 2},
        "budgetFit": {"low": 5, "moderate": 4, "high": 3},
        "skillFit": {"junior": 3, "intermediate": 5, "senior": 4},
        "trafficFit": {"steady": 2, "spiky": 5, "streaming": 3, "extreme_peak": 3, "batch": 3},
        "domainFit": {
            "Content Portal and Marketing": 4,
            "General SaaS": 4,
            "Internal Business Tool": 4,
            "Ecommerce and Retail": 3,
            "Developer Platform and Extensions": 3,
            "IoT and Telemetry": 3,
            "Data Analytics and Media": 2,
            "Fintech and Banking": 2,
            "Healthcare and Compliance": 2,
            "High Concurrency Ticketing and Gaming": 1,
        },
        "positiveKeywords": [
            "serverless", "lambda", "cloud functions", "pay per use", "zero ops",
            "no server management", "spiky", "unpredictable", "sporadic", "webhook",
            "idle periods", "prototype", "bursty", "scheduled jobs", "edge functions"
        ],
        "negativeKeywords": [
            "serverless", "cold start", "cold starts", "vendor lock in", "long running",
            "on premise", "predictable latency"
        ],
        "strengths": [
            "Scales to zero during idle hours so baseline cost is minimal",
            "Eliminates OS patching, capacity planning, and server upkeep",
            "Automatic burst scaling for unpredictable webhook or API spikes"
        ],
        "weaknesses": [
            "Cold start latency hurts strict real time response guarantees",
            "Execution duration caps block long running compute tasks",
            "Strong coupling to cloud provider APIs creates lock in"
        ],
        "tradeoffs": {
            "scalability": "High elastic burst scaling managed by cloud vendor",
            "latency": "Variable due to cold starts on infrequent functions",
            "cost": "Very Low at low/spiky volume; expensive at sustained high load",
            "operations": "Very Low server ops; distributed log aggregation needed",
            "consistency": "Depends on managed cloud database capabilities",
            "primaryRisk": "Cloud vendor lock in and sudden bill spikes under sustained load"
        },
        "curatedStacks": [
            {
                "name": "AWS Serverless Web Stack",
                "frontend": "Next.js or React on CDN",
                "backend": "TypeScript AWS Lambda with API Gateway",
                "database": "DynamoDB or Aurora Serverless",
                "infra": "AWS CloudWatch and IAM",
                "rationale": "Pay per invocation stack with zero persistent server provisioning"
            },
            {
                "name": "Edge Workers Lightweight Stack",
                "frontend": "Vite React SPA",
                "backend": "Cloudflare Workers",
                "database": "Cloudflare D1 and KV Store",
                "infra": "Global Edge Network",
                "rationale": "Near zero cold start overhead for lightweight global APIs"
            }
        ],
        "diagramNodes": [
            {"layer": "Edge & Routing", "nodes": ["CDN Static Assets", "API Gateway"]},
            {"layer": "Ephemeral Compute", "nodes": ["Auth Function", "Webhook Function", "Report Function"]},
            {"layer": "Managed BaaS", "nodes": ["Serverless DB", "Object Storage"]}
        ]
    },
    {
        "styleId": "microkernel",
        "styleName": "Microkernel (Plugin) Architecture",
        "shortTag": "Extensible Core and Plugins",
        "literatureSource": "Mark Richards, Software Architecture Patterns (O'Reilly, 2015)",
        "reviewDate": "October 2026",
        "summary": (
            "Separates a lean, stable core system from independent plugin modules "
            "that extend domain rules, integrations, or workflows. Ideal for customizable "
            "platforms, developer tools, rule engines, and third party extension ecosystems."
        ),
        "capabilities": {
            "scalability": 3,
            "security": 3,
            "performance": 4,
            "maintainability": 4,
            "extensibility": 5,
            "simplicity": 3,
            "consistency": 4,
            "faultIsolation": 3,
        },
        "teamFit": {"small": 4, "medium": 5, "growing": 4, "large": 3},
        "budgetFit": {"low": 4, "moderate": 5, "high": 4},
        "skillFit": {"junior": 2, "intermediate": 5, "senior": 5},
        "trafficFit": {"steady": 5, "spiky": 3, "streaming": 2, "extreme_peak": 2, "batch": 3},
        "domainFit": {
            "Developer Platform and Extensions": 5,
            "General SaaS": 4,
            "Internal Business Tool": 3,
            "Data Analytics and Media": 3,
            "Ecommerce and Retail": 3,
            "Healthcare and Compliance": 3,
            "Fintech and Banking": 2,
            "Content Portal and Marketing": 2,
            "IoT and Telemetry": 2,
            "High Concurrency Ticketing and Gaming": 2,
        },
        "positiveKeywords": [
            "plugin", "plugins", "extension", "extensions", "marketplace", "extensible",
            "customizable", "workflow engine", "rule engine", "ide", "sdk", "add on",
            "tenant customization", "modular integrations", "microkernel"
        ],
        "negativeKeywords": [
            "microkernel", "no plugins"
        ],
        "strengths": [
            "Core kernel stays small, stable, and isolated from volatile features",
            "Customers or partners can add capabilities without changing core code",
            "Features can be toggled or versioned cleanly per tenant"
        ],
        "weaknesses": [
            "Designing stable versioned plugin contracts requires careful upfront design",
            "Poorly isolated plugins can degrade core memory or security",
            "Not natively designed for distributed hyperscale compute"
        ],
        "tradeoffs": {
            "scalability": "Moderate: scales via core application instances",
            "latency": "Low: plugins execute in process or via local hooks",
            "cost": "Low to Moderate: single core runtime deployment",
            "operations": "Moderate: plugin registry and compatibility validation",
            "consistency": "Strong when plugins share core persistence boundaries",
            "primaryRisk": "Breaking plugin API contracts across core upgrades"
        },
        "curatedStacks": [
            {
                "name": "TypeScript Plugin Platform Stack",
                "frontend": "React Dynamic Extension Host",
                "backend": "Node.js Core Runtime with Sandboxed Plugin Registry",
                "database": "PostgreSQL",
                "infra": "Single Container Host with Plugin Store",
                "rationale": "Dynamic capability loading with typed extension contracts"
            },
            {
                "name": "Python Extensible Engine Stack",
                "frontend": "React Web Console",
                "backend": "FastAPI Core with Pluggy Hook Specification",
                "database": "PostgreSQL",
                "infra": "Docker Host",
                "rationale": "Clean hook based extension model for rule engines and tools"
            }
        ],
        "diagramNodes": [
            {"layer": "Core System", "nodes": ["Minimal Kernel Engine", "Plugin Registry & Contract"]},
            {"layer": "Extension Modules", "nodes": ["Plugin A: Connector", "Plugin B: Custom Rules", "Plugin C: Exporter"]},
            {"layer": "Storage", "nodes": ["Core Relational DB"]}
        ]
    },
    {
        "styleId": "space_based",
        "styleName": "Space Based Architecture",
        "shortTag": "In Memory Extreme Concurrency",
        "literatureSource": "Mark Richards & Neal Ford, Fundamentals of Software Architecture (O'Reilly, 2020)",
        "reviewDate": "October 2026",
        "summary": (
            "Eliminates central database bottlenecks by keeping active state in "
            "distributed in memory data grids alongside elastic processing units. "
            "Purpose built for extreme concurrency, flash sales, ticketing, and ultra low latency."
        ),
        "capabilities": {
            "scalability": 5,
            "security": 3,
            "performance": 5,
            "maintainability": 2,
            "extensibility": 2,
            "simplicity": 1,
            "consistency": 2,
            "faultIsolation": 4,
        },
        "teamFit": {"small": 1, "medium": 2, "growing": 4, "large": 5},
        "budgetFit": {"low": 1, "moderate": 2, "high": 5},
        "skillFit": {"junior": 1, "intermediate": 2, "senior": 5},
        "trafficFit": {"steady": 2, "spiky": 4, "streaming": 4, "extreme_peak": 5, "batch": 1},
        "domainFit": {
            "High Concurrency Ticketing and Gaming": 5,
            "Ecommerce and Retail": 3,
            "Fintech and Banking": 3,
            "IoT and Telemetry": 3,
            "General SaaS": 1,
            "Internal Business Tool": 1,
            "Content Portal and Marketing": 1,
            "Healthcare and Compliance": 1,
            "Developer Platform and Extensions": 1,
            "Data Analytics and Media": 2,
        },
        "positiveKeywords": [
            "flash sale", "ticketing", "concert tickets", "bidding", "auction", "gaming",
            "leaderboard", "in memory", "data grid", "extreme concurrency", "sub 20ms",
            "ultra low latency", "100k concurrent", "million concurrent", "space based"
        ],
        "negativeKeywords": [
            "space based", "in memory grid", "low budget"
        ],
        "strengths": [
            "Removes relational database lock contention under massive concurrent writes",
            "Predictable single digit millisecond read and write latency",
            "Linear elasticity by adding processing units to the memory grid"
        ],
        "weaknesses": [
            "Very high infrastructure RAM cost and distributed state complexity",
            "Eventual async persistence risks data collision during network splits",
            "Severe overkill for ordinary SaaS or CRUD applications"
        ],
        "tradeoffs": {
            "scalability": "Extreme: memory partitioned processing units scale linearly",
            "latency": "Ultra Low: memory speed state access without disk locks",
            "cost": "Very High: distributed RAM cluster and specialized engineers",
            "operations": "High: cache replication, split brain recovery, async writers",
            "consistency": "Eventual persistence between RAM grid and backing DB",
            "primaryRisk": "State loss or data inconsistency during grid node failures"
        },
        "curatedStacks": [
            {
                "name": "Java In Memory Data Grid Stack",
                "frontend": "React WebSocket Client",
                "backend": "Spring Boot Processing Units with Hazelcast",
                "database": "Hazelcast IMDG backed asynchronously by PostgreSQL",
                "infra": "Kubernetes Stateful Memory Cluster",
                "rationale": "Battle tested partitioned memory grid for high concurrency auctions and ticketing"
            },
            {
                "name": "Go Clustered Cache Grid Stack",
                "frontend": "Lightweight SPA Client",
                "backend": "Go Processing Workers",
                "database": "Redis Cluster Memory Grid with Kafka Async Persister",
                "infra": "Multi Node High Memory Cloud VMs",
                "rationale": "Ultra low latency state mutations with durable asynchronous database sync"
            }
        ],
        "diagramNodes": [
            {"layer": "Virtualized Middleware", "nodes": ["Messaging Grid", "Data Grid Replication"]},
            {"layer": "Processing Units", "nodes": ["Unit 1 (Code + Cache)", "Unit 2 (Code + Cache)"]},
            {"layer": "Async Persistence", "nodes": ["Data Pump Writer", "Backing Relational DB"]}
        ]
    },
    {
        "styleId": "pipe_and_filter",
        "styleName": "Pipe and Filter Architecture",
        "shortTag": "Composable Processing Pipelines",
        "literatureSource": "Mary Shaw & David Garlan, Software Architecture: Perspectives on an Emerging Discipline (Prentice Hall, 1996)",
        "reviewDate": "October 2026",
        "summary": (
            "Structures computation as sequential, stateless filter stages connected "
            "by data pipes. Excels at ETL data warehousing, batch analytics, compiler "
            "passes, and media or ML transformation pipelines."
        ),
        "capabilities": {
            "scalability": 4,
            "security": 3,
            "performance": 3,
            "maintainability": 4,
            "extensibility": 5,
            "simplicity": 4,
            "consistency": 3,
            "faultIsolation": 4,
        },
        "teamFit": {"small": 5, "medium": 5, "growing": 4, "large": 3},
        "budgetFit": {"low": 4, "moderate": 5, "high": 4},
        "skillFit": {"junior": 3, "intermediate": 5, "senior": 4},
        "trafficFit": {"steady": 2, "spiky": 2, "streaming": 4, "extreme_peak": 1, "batch": 5},
        "domainFit": {
            "Data Analytics and Media": 5,
            "IoT and Telemetry": 4,
            "Developer Platform and Extensions": 3,
            "Healthcare and Compliance": 2,
            "General SaaS": 2,
            "Internal Business Tool": 2,
            "Ecommerce and Retail": 1,
            "Fintech and Banking": 2,
            "Content Portal and Marketing": 1,
            "High Concurrency Ticketing and Gaming": 1,
        },
        "positiveKeywords": [
            "etl", "pipeline", "pipelines", "batch", "data warehouse", "ingestion",
            "transcoding", "video processing", "image processing", "transform",
            "ml preprocessing", "csv", "log processing", "stages", "pipe and filter", "airflow"
        ],
        "negativeKeywords": [
            "pipe and filter", "interactive ui"
        ],
        "strengths": [
            "Filters can be reused, reordered, or tested independently in isolation",
            "Clear linear data flow simplifies throughput tuning per stage",
            "Parallel execution across independent batches or partitions"
        ],
        "weaknesses": [
            "Unsuitable for interactive request/response user applications",
            "End to end latency accumulates across every intermediate stage",
            "Parsing overhead between serialized stages if payloads are huge"
        ],
        "tradeoffs": {
            "scalability": "High per stage parallel worker scaling",
            "latency": "Batch oriented; higher end to end stage latency",
            "cost": "Low to Moderate: workers run only during pipeline windows",
            "operations": "Low to Moderate: DAG scheduling and retry checkpoints",
            "consistency": "Idempotent stage outputs with checkpoint recovery",
            "primaryRisk": "Bottleneck stage stalling downstream pipeline throughput"
        },
        "curatedStacks": [
            {
                "name": "Python Data Pipeline Stack",
                "frontend": "Admin Job Status Dashboard",
                "backend": "Python Workers orchestrated by Prefect or Airflow",
                "database": "PostgreSQL and Parquet Object Storage",
                "infra": "Worker Pool Containers",
                "rationale": "Clean Python ecosystem for ETL, ML prep, and batch media transforms"
            },
            {
                "name": "Streaming Transform Stack",
                "frontend": "Monitoring UI",
                "backend": "Apache Beam or Go Stream Filters",
                "database": "ClickHouse and S3 Storage",
                "infra": "Apache Kafka Pipes",
                "rationale": "Composable high volume transformation stages with backpressure"
            }
        ],
        "diagramNodes": [
            {"layer": "Source", "nodes": ["Raw Input Stream / Files"]},
            {"layer": "Filter Pipeline", "nodes": ["Filter 1: Parse", "Filter 2: Validate", "Filter 3: Transform"]},
            {"layer": "Sink", "nodes": ["Warehouse / Output Store"]}
        ]
    },
    {
        "styleId": "jamstack_edge",
        "styleName": "Client Server Jamstack (Static Edge)",
        "shortTag": "Prebuilt Edge UI plus APIs",
        "literatureSource": "Mathias Biilmann & Phil Hawksworth, Modern Web Development on the JAMstack (O'Reilly, 2019)",
        "reviewDate": "October 2026",
        "summary": (
            "Serves pre rendered pages globally from edge CDNs while delegating "
            "dynamic actions to lightweight APIs. Provides blazing global read speed, "
            "tiny hosting cost, and minimal attack surface for content and portal apps."
        ),
        "capabilities": {
            "scalability": 5,
            "security": 5,
            "performance": 5,
            "maintainability": 4,
            "extensibility": 3,
            "simplicity": 5,
            "consistency": 3,
            "faultIsolation": 4,
        },
        "teamFit": {"small": 5, "medium": 4, "growing": 3, "large": 2},
        "budgetFit": {"low": 5, "moderate": 5, "high": 3},
        "skillFit": {"junior": 5, "intermediate": 5, "senior": 3},
        "trafficFit": {"steady": 5, "spiky": 5, "streaming": 1, "extreme_peak": 3, "batch": 2},
        "domainFit": {
            "Content Portal and Marketing": 5,
            "Ecommerce and Retail": 3,
            "General SaaS": 3,
            "Internal Business Tool": 3,
            "Developer Platform and Extensions": 3,
            "Data Analytics and Media": 2,
            "Fintech and Banking": 1,
            "Healthcare and Compliance": 2,
            "IoT and Telemetry": 1,
            "High Concurrency Ticketing and Gaming": 1,
        },
        "positiveKeywords": [
            "static", "cdn", "seo", "documentation", "marketing", "blog", "portal",
            "landing page", "content site", "jamstack", "edge", "read heavy",
            "storefront", "minimal backend", "fast page load"
        ],
        "negativeKeywords": [
            "heavy backend transactions", "complex stateful workflow"
        ],
        "strengths": [
            "Global CDN caching serves content in milliseconds at near zero cost",
            "Eliminates direct database exposure on public read paths",
            "Simple developer workflow with atomic preview deployments"
        ],
        "weaknesses": [
            "Complex multi step server workflows still require a dedicated backend API",
            "Massive catalogs can slow static site rebuilds",
            "Not intended for stateful compute heavy backend systems"
        ],
        "tradeoffs": {
            "scalability": "Very High on static CDN reads",
            "latency": "Very Low global TTFB via edge POP caching",
            "cost": "Very Low: static hosting tiers and minimal API compute",
            "operations": "Very Low: automated Git push edge builds",
            "consistency": "Cache invalidation delay between CMS edits and edge",
            "primaryRisk": "Outgrowing static rendering when backend rules get complex"
        },
        "curatedStacks": [
            {
                "name": "Modern Edge Web Stack",
                "frontend": "Astro or Next.js Static Export",
                "backend": "Lightweight REST or Edge Functions",
                "database": "Supabase PostgreSQL and Headless CMS",
                "infra": "Global CDN Hosting",
                "rationale": "Top SEO speed and security for content portals and lightweight SaaS"
            },
            {
                "name": "React Vite Edge Stack",
                "frontend": "React with Vite Static Bundle",
                "backend": "Managed Auth and REST API",
                "database": "PostgreSQL",
                "infra": "Cloudflare Pages CDN",
                "rationale": "Instant global asset delivery with clean API separation"
            }
        ],
        "diagramNodes": [
            {"layer": "Global Edge", "nodes": ["CDN Cached UI", "Prebuilt Assets"]},
            {"layer": "API Services", "nodes": ["Auth Endpoint", "Form & Search API"]},
            {"layer": "Content & Data", "nodes": ["Headless CMS", "Managed DB"]}
        ]
    },
    {
        "styleId": "hexagonal_architecture",
        "styleName": "Hexagonal (Ports and Adapters)",
        "shortTag": "Isolated Testable Domain Core",
        "literatureSource": "Alistair Cockburn, Hexagonal Architecture (2005); Vaughn Vernon, Implementing Domain Driven Design (2013)",
        "reviewDate": "October 2026",
        "summary": (
            "Places core business rules at the center behind technology neutral ports, "
            "while databases, UIs, and third party APIs plug in via swappable adapters. "
            "Ideal for regulated fintech, healthcare, and complex high compliance systems."
        ),
        "capabilities": {
            "scalability": 3,
            "security": 5,
            "performance": 4,
            "maintainability": 5,
            "extensibility": 5,
            "simplicity": 2,
            "consistency": 5,
            "faultIsolation": 3,
        },
        "teamFit": {"small": 3, "medium": 5, "growing": 5, "large": 4},
        "budgetFit": {"low": 3, "moderate": 5, "high": 5},
        "skillFit": {"junior": 1, "intermediate": 4, "senior": 5},
        "trafficFit": {"steady": 5, "spiky": 3, "streaming": 3, "extreme_peak": 2, "batch": 3},
        "domainFit": {
            "Fintech and Banking": 5,
            "Healthcare and Compliance": 5,
            "General SaaS": 4,
            "Ecommerce and Retail": 3,
            "Developer Platform and Extensions": 4,
            "Internal Business Tool": 3,
            "IoT and Telemetry": 2,
            "Data Analytics and Media": 2,
            "Content Portal and Marketing": 1,
            "High Concurrency Ticketing and Gaming": 2,
        },
        "positiveKeywords": [
            "hexagonal", "ports and adapters", "fintech", "banking", "payment",
            "healthcare", "hipaa", "compliance", "audit", "swappable", "testability",
            "domain driven", "ddd", "multiple providers", "strict security",
            "business rules", "regulatory", "isolation", "clean architecture"
        ],
        "negativeKeywords": [
            "simple crud", "minimal boilerplate"
        ],
        "strengths": [
            "Core business logic runs in unit tests with zero database or API mocks",
            "Third party vendors and databases can be swapped behind clean ports",
            "Enforces strict security and validation boundaries around domain entities"
        ],
        "weaknesses": [
            "Requires extra interface, DTO, and mapper boilerplate",
            "Steeper onboarding curve for junior developers unfamiliar with DDD",
            "Overkill for simple CRUD forms without rich domain invariants"
        ],
        "tradeoffs": {
            "scalability": "Moderate: scales via modular monolith or extracted services",
            "latency": "Low: in process port calls with clean serialization boundaries",
            "cost": "Moderate: higher initial engineering effort, lower long term rework",
            "operations": "Low to Moderate: single deployable unit or clean service hosts",
            "consistency": "Strong ACID domain invariants protected inside the core",
            "primaryRisk": "Excessive abstraction boilerplate on simple data flows"
        },
        "curatedStacks": [
            {
                "name": "Enterprise Domain Core Stack",
                "frontend": "React with TypeScript",
                "backend": "Java Spring Boot or NestJS Ports and Adapters",
                "database": "PostgreSQL with Strict Audit Log",
                "infra": "Hardened Private Cloud Container",
                "rationale": "Protects regulated domain invariants and allows clean provider swapping"
            },
            {
                "name": "Python Typed Domain Stack",
                "frontend": "React TypeScript SPA",
                "backend": "Python FastAPI with Pydantic Domain Core",
                "database": "PostgreSQL via Repository Ports",
                "infra": "Single Hardened Container Host",
                "rationale": "High test coverage and clean adapter isolation for AI or payment providers"
            }
        ],
        "diagramNodes": [
            {"layer": "Driving Adapters", "nodes": ["REST Controller", "CLI / Batch Runner"]},
            {"layer": "Domain Core", "nodes": ["Input Ports", "Pure Business Entities", "Output Ports"]},
            {"layer": "Driven Adapters", "nodes": ["SQL Repository Adapter", "External API Adapter"]}
        ]
    }
]


# Preset demo scenarios grounded in real software engineering trade offs (including the assignment's own project!)
PRESET_SCENARIOS = [
    {
        "id": "assignment_advisor",
        "label": "Two Student AI Advisor Project",
        "systemName": "AI Architecture Advisor",
        "domain": "General SaaS",
        "teamSize": "small",
        "budget": "low",
        "teamSkill": "intermediate",
        "trafficPattern": "steady",
        "qualityAttributes": {
            "scalability": 3,
            "security": 4,
            "performance": 3,
            "maintainability": 5,
            "extensibility": 3,
            "simplicity": 5,
            "consistency": 4,
            "faultIsolation": 2,
        },
        "functionalNeeds": (
            "Web application where teams describe their software system and receive grounded "
            "architectural style recommendations from a curated knowledge base, technology stack "
            "suggestions, side by side tradeoffs, follow up refinement, and report export."
        ),
        "technicalConstraints": (
            "Delivered by two students in six months with 15 hours per week each, limited cash budget, "
            "single hosting environment, avoid microservices and kubernetes overhead."
        ),
    },
    {
        "id": "enterprise_marketplace",
        "label": "Global Multi Squad Marketplace",
        "systemName": "Global Commerce Platform",
        "domain": "Ecommerce and Retail",
        "teamSize": "large",
        "budget": "high",
        "teamSkill": "senior",
        "trafficPattern": "spiky",
        "qualityAttributes": {
            "scalability": 5,
            "security": 4,
            "performance": 4,
            "maintainability": 4,
            "extensibility": 4,
            "simplicity": 1,
            "consistency": 2,
            "faultIsolation": 5,
        },
        "functionalNeeds": (
            "Global ecommerce marketplace with 40 engineers across 6 autonomous squads. Each squad "
            "owns catalog, checkout, search, or fulfillment and must deploy independently with polyglot services."
        ),
        "technicalConstraints": (
            "Requires isolated fault domains, independent horizontal autoscaling per bounded context, "
            "and Kubernetes multi region deployment."
        ),
    },
    {
        "id": "iot_telemetry",
        "label": "Real Time IoT Fleet Telemetry",
        "systemName": "Fleet Telemetry Hub",
        "domain": "IoT and Telemetry",
        "teamSize": "medium",
        "budget": "moderate",
        "teamSkill": "senior",
        "trafficPattern": "streaming",
        "qualityAttributes": {
            "scalability": 5,
            "security": 4,
            "performance": 4,
            "maintainability": 4,
            "extensibility": 5,
            "simplicity": 2,
            "consistency": 2,
            "faultIsolation": 5,
        },
        "functionalNeeds": (
            "Ingest continuous sensor events from 250000 delivery vehicles, detect threshold anomalies "
            "in real time, trigger alert notifications, and feed analytics consumers asynchronously."
        ),
        "technicalConstraints": (
            "Producers and consumers must remain decoupled via message broker topics with durable event replay."
        ),
    },
    {
        "id": "fintech_compliance",
        "label": "Regulated Core Banking Ledger",
        "systemName": "Core Settlement Ledger",
        "domain": "Fintech and Banking",
        "teamSize": "medium",
        "budget": "moderate",
        "teamSkill": "senior",
        "trafficPattern": "steady",
        "qualityAttributes": {
            "scalability": 3,
            "security": 5,
            "performance": 4,
            "maintainability": 5,
            "extensibility": 4,
            "simplicity": 2,
            "consistency": 5,
            "faultIsolation": 3,
        },
        "functionalNeeds": (
            "Core payment settlement and compliance audit system integrating multiple swappable payment "
            "gateways and KYC verification providers with strict ACID ledger rules."
        ),
        "technicalConstraints": (
            "Domain logic must be unit testable without external providers or databases for regulatory audit."
        ),
    },
    {
        "id": "plugin_workflow",
        "label": "Extensible Workflow Plugin Hub",
        "systemName": "Workflow Plugin Engine",
        "domain": "Developer Platform and Extensions",
        "teamSize": "medium",
        "budget": "moderate",
        "teamSkill": "intermediate",
        "trafficPattern": "steady",
        "qualityAttributes": {
            "scalability": 3,
            "security": 4,
            "performance": 4,
            "maintainability": 4,
            "extensibility": 5,
            "simplicity": 3,
            "consistency": 4,
            "faultIsolation": 3,
        },
        "functionalNeeds": (
            "Developer automation platform where customers install custom marketplace plugins, rule packs, "
            "and third party connectors on top of a stable execution core."
        ),
        "technicalConstraints": (
            "Core engine must remain untouched when partners publish new plugin extensions."
        ),
    },
]
