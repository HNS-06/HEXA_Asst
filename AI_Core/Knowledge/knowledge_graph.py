"""
HEXA OS - Knowledge Graph
==============================
Manages relationships between concepts, entities, and knowledge.
Enables semantic queries and contextual understanding.
"""

import json
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class GraphNode:
    """A node in the knowledge graph."""
    id: Optional[int] = None
    node_type: str = "concept"
    label: str = ""
    properties: dict = field(default_factory=dict)
    embedding: Optional[list[float]] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.node_type,
            "label": self.label,
            "properties": self.properties,
        }


@dataclass
class GraphEdge:
    """An edge (relationship) in the knowledge graph."""
    id: Optional[int] = None
    source_id: int = 0
    target_id: int = 0
    relationship: str = "related_to"
    weight: float = 1.0
    properties: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)


class KnowledgeGraph:
    """Graph-based knowledge representation for HEXA OS.

    Stores and queries relationships between:
    - Projects and files
    - People and organizations
    - Technologies and concepts
    - Tasks and goals
    - Learning topics
    """

    # Relationship types
    RELATIONSHIPS = {
        "related_to": "Related to",
        "part_of": "Part of",
        "depends_on": "Depends on",
        "created_by": "Created by",
        "uses": "Uses",
        "learned_from": "Learned from",
        "reminds_of": "Reminds of",
        "similar_to": "Similar to",
        "parent_of": "Parent of",
        "child_of": "Child of",
        "collaborates_with": "Collaborates with",
        "taught_by": "Taught by",
    }

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._node_cache: dict[int, GraphNode] = {}
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the knowledge graph."""
        if self._initialized:
            return
        await self._load_from_db()
        self._initialized = True
        logger.info("Knowledge Graph initialized")

    async def _load_from_db(self) -> None:
        """Load existing graph from database."""
        if not self.db:
            return
        try:
            nodes = self.db.fetch_all("SELECT * FROM knowledge_nodes")
            for row in nodes:
                node = GraphNode(
                    id=row["id"],
                    node_type=row["node_type"],
                    label=row["label"],
                    properties=json.loads(row["properties"]) if row["properties"] else {},
                )
                self._node_cache[node.id] = node
            logger.info(f"Loaded {len(self._node_cache)} knowledge nodes")
        except Exception as e:
            logger.debug(f"Knowledge graph load: {e}")

    # â”€â”€ Node Operations â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def add_node(
        self,
        label: str,
        node_type: str = "concept",
        properties: Optional[dict] = None,
    ) -> GraphNode:
        """Add a node to the knowledge graph."""
        node = GraphNode(
            node_type=node_type,
            label=label,
            properties=properties or {},
        )

        if self.db:
            cursor = self.db.execute(
                "INSERT INTO knowledge_nodes (node_type, label, properties) VALUES (?, ?, ?)",
                (node_type, label, json.dumps(node.properties)),
            )
            node.id = cursor.lastrowid
            self._node_cache[node.id] = node

        logger.debug(f"Added node: {label} ({node_type})")
        return node

    async def get_node(self, node_id: int) -> Optional[GraphNode]:
        """Get a node by ID."""
        if node_id in self._node_cache:
            return self._node_cache[node_id]

        if self.db:
            row = self.db.fetch_one(
                "SELECT * FROM knowledge_nodes WHERE id = ?", (node_id,)
            )
            if row:
                node = GraphNode(
                    id=row["id"],
                    node_type=row["node_type"],
                    label=row["label"],
                    properties=json.loads(row["properties"]) if row["properties"] else {},
                )
                self._node_cache[node.id] = node
                return node
        return None

    async def find_nodes(
        self,
        label: Optional[str] = None,
        node_type: Optional[str] = None,
        limit: int = 50,
    ) -> list[GraphNode]:
        """Find nodes by label or type."""
        query = "SELECT * FROM knowledge_nodes WHERE 1=1"
        params = []

        if label:
            query += " AND label LIKE ?"
            params.append(f"%{label}%")
        if node_type:
            query += " AND node_type = ?"
            params.append(node_type)

        query += f" LIMIT {limit}"

        if self.db:
            rows = self.db.fetch_all(query, tuple(params))
            return [
                GraphNode(
                    id=row["id"],
                    node_type=row["node_type"],
                    label=row["label"],
                    properties=json.loads(row["properties"]) if row["properties"] else {},
                )
                for row in rows
            ]
        return []

    async def delete_node(self, node_id: int) -> bool:
        """Delete a node and its edges."""
        if self.db:
            self.db.execute("DELETE FROM knowledge_edges WHERE source_id = ? OR target_id = ?", (node_id, node_id))
            self.db.execute("DELETE FROM knowledge_nodes WHERE id = ?", (node_id,))
            self._node_cache.pop(node_id, None)
            return True
        return False

    # â”€â”€ Edge Operations â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def add_edge(
        self,
        source_id: int,
        target_id: int,
        relationship: str = "related_to",
        weight: float = 1.0,
        properties: Optional[dict] = None,
    ) -> GraphEdge:
        """Add a relationship between two nodes."""
        edge = GraphEdge(
            source_id=source_id,
            target_id=target_id,
            relationship=relationship,
            weight=weight,
            properties=properties or {},
        )

        if self.db:
            cursor = self.db.execute(
                """INSERT INTO knowledge_edges (source_id, target_id, relationship, weight, properties)
                   VALUES (?, ?, ?, ?, ?)""",
                (source_id, target_id, relationship, weight, json.dumps(edge.properties)),
            )
            edge.id = cursor.lastrowid

        logger.debug(f"Added edge: {source_id} -[{relationship}]-> {target_id}")
        return edge

    async def get_edges(
        self,
        node_id: int,
        direction: str = "both",
        relationship: Optional[str] = None,
    ) -> list[dict]:
        """Get all edges connected to a node."""
        if not self.db:
            return []

        edges = []
        query_params = []

        if direction in ("outgoing", "both"):
            query = "SELECT * FROM knowledge_edges WHERE source_id = ?"
            params = [node_id]
            if relationship:
                query += " AND relationship = ?"
                params.append(relationship)
            rows = self.db.fetch_all(query, tuple(params))
            for row in rows:
                target = await self.get_node(row["target_id"])
                edges.append({
                    "edge_id": row["id"],
                    "direction": "outgoing",
                    "relationship": row["relationship"],
                    "weight": row["weight"],
                    "target_node": target.to_dict() if target else None,
                })

        if direction in ("incoming", "both"):
            query = "SELECT * FROM knowledge_edges WHERE target_id = ?"
            params = [node_id]
            if relationship:
                query += " AND relationship = ?"
                params.append(relationship)
            rows = self.db.fetch_all(query, tuple(params))
            for row in rows:
                source = await self.get_node(row["source_id"])
                edges.append({
                    "edge_id": row["id"],
                    "direction": "incoming",
                    "relationship": row["relationship"],
                    "weight": row["weight"],
                    "source_node": source.to_dict() if source else None,
                })

        return edges

    async def find_path(
        self,
        start_id: int,
        end_id: int,
        max_depth: int = 5,
    ) -> Optional[list[dict]]:
        """Find shortest path between two nodes using BFS."""
        if not self.db:
            return None

        visited = {start_id}
        queue = [(start_id, [])]
        max_visited = 1000  # Guard limit to avoid unbounded queue growth

        while queue and len(visited) < max_visited:
            current, path = queue.pop(0)
            if current == end_id:
                return path

            if len(path) >= max_depth:
                continue

            edges = await self.get_edges(current, direction="outgoing")
            for edge in edges:
                target_id = edge.get("target_node", {}).get("id")
                if target_id and target_id not in visited:
                    visited.add(target_id)
                    queue.append((target_id, path + [edge]))

        return None

    # â”€â”€ Semantic Queries â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def get_related_concepts(
        self,
        label: str,
        max_depth: int = 2,
    ) -> list[dict]:
        """Get concepts related to a given label."""
        nodes = await self.find_nodes(label=label, limit=5)
        if not nodes:
            return []

        results = []
        visited = set()

        for node in nodes:
            edges = await self.get_edges(node.id, direction="both")
            for edge in edges:
                related = edge.get("target_node") or edge.get("source_node")
                if related and related["id"] not in visited:
                    visited.add(related["id"])
                    results.append({
                        "node": related,
                        "relationship": edge["relationship"],
                        "distance": 1,
                    })

        return results

    async def get_context_for_query(self, query: str) -> dict:
        """Get knowledge graph context relevant to a query."""
        words = query.lower().split()
        relevant_nodes = []

        for word in words:
            if len(word) > 3:
                nodes = await self.find_nodes(label=word, limit=5)
                relevant_nodes.extend(nodes)

        context = {
            "relevant_nodes": [n.to_dict() for n in relevant_nodes[:10]],
            "relationships": [],
        }

        for node in relevant_nodes[:5]:
            edges = await self.get_edges(node.id, direction="both")
            context["relationships"].extend(edges[:3])

        return context

    # â”€â”€ Learning â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def learn_relationship(
        self,
        entity_a: str,
        entity_b: str,
        relationship: str = "related_to",
        context: str = "",
    ) -> tuple[GraphNode, GraphNode, GraphEdge]:
        """Learn a new relationship between two entities."""
        # Find or create nodes
        nodes_a = await self.find_nodes(label=entity_a, limit=1)
        node_a = nodes_a[0] if nodes_a else await self.add_node(entity_a, "entity")

        nodes_b = await self.find_nodes(label=entity_b, limit=1)
        node_b = nodes_b[0] if nodes_b else await self.add_node(entity_b, "entity")

        # Check if edge already exists
        existing = await self.get_edges(node_a.id, direction="outgoing", relationship=relationship)
        for edge in existing:
            if edge.get("target_node", {}).get("id") == node_b.id:
                # Reinforce existing relationship
                if self.db:
                    self.db.execute(
                        "UPDATE knowledge_edges SET weight = MIN(weight + 0.1, 5.0) WHERE id = ?",
                        (edge["edge_id"],),
                    )
                return node_a, node_b, GraphEdge(id=edge["edge_id"], weight=edge["weight"] + 0.1)

        edge = await self.add_edge(
            node_a.id, node_b.id, relationship,
            properties={"context": context} if context else {},
        )
        return node_a, node_b, edge

    def get_stats(self) -> dict:
        """Get knowledge graph statistics."""
        if not self.db:
            return {"nodes": 0, "edges": 0}

        try:
            nodes = self.db.fetch_one("SELECT COUNT(*) as cnt FROM knowledge_nodes")
            edges = self.db.fetch_one("SELECT COUNT(*) as cnt FROM knowledge_edges")
            return {
                "nodes": nodes["cnt"] if nodes else 0,
                "edges": edges["cnt"] if edges else 0,
                "cached_nodes": len(self._node_cache),
            }
        except Exception:
            return {"nodes": 0, "edges": 0}
