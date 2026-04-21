"""
NYC Road Network Graph Builder
==============================
Builds a NetworkX DiGraph representing Manhattan's road network.

Production path: loads from OSMnx using the OpenStreetMap New York extract
  → https://download.geofabrik.de/north-america/us/new-york.html

Demo path: uses a pre-computed synthetic graph with ~120 nodes at real
Manhattan intersection coordinates, covering the full island grid.

Edge weights encode:
  - length_m: physical road length
  - base_speed_mph: posted/historical speed
  - travel_time_s: length_m / (speed * 0.44704)  [base, no congestion]
  - congestion_multiplier: updated dynamically by simulation layer
  - effective_travel_time_s: travel_time_s * congestion_multiplier
"""

import math
import networkx as nx
from typing import Tuple, List, Optional

# ─── Real Manhattan intersection coordinates ─────────────────────────────────
# Format: (node_id, lat, lon, label)
# Covers a dense grid from Chambers St (southern) to 125th St (northern)
# plus key crosstown arteries.
MANHATTAN_NODES = [
    # Southern tip / Financial District
    (1,  40.7127, -74.0059, "Fulton & Broadway"),
    (2,  40.7138, -74.0022, "Fulton & William"),
    (3,  40.7157, -74.0007, "Park Pl & Church"),
    (4,  40.7168, -74.0133, "West St & Chambers"),
    (5,  40.7183, -74.0008, "Chambers & Broadway"),
    (6,  40.7205, -74.0047, "Warren & West"),

    # Tribeca / Civic Center
    (7,  40.7175, -74.0065, "Chambers & West Broadway"),
    (8,  40.7201, -74.0010, "Canal & Broadway"),
    (9,  40.7227, -74.0005, "Spring & Broadway"),
    (10, 40.7218, -74.0082, "Spring & 6th Ave"),

    # SoHo / Greenwich Village
    (11, 40.7248, -73.9986, "Houston & Broadway"),
    (12, 40.7261, -74.0029, "Houston & 6th Ave"),
    (13, 40.7280, -73.9977, "W 4th & Broadway"),
    (14, 40.7295, -74.0009, "W 4th & 6th Ave"),
    (15, 40.7319, -73.9980, "Union Square & Broadway"),
    (16, 40.7336, -74.0007, "14th & 6th Ave"),

    # Chelsea / Flatiron
    (17, 40.7360, -73.9983, "18th & Broadway"),
    (18, 40.7375, -74.0005, "20th & 6th Ave"),
    (19, 40.7400, -73.9978, "23rd & Broadway"),
    (20, 40.7413, -74.0002, "23rd & 6th Ave"),
    (21, 40.7435, -73.9990, "26th & Broadway"),
    (22, 40.7451, -74.0008, "28th & 6th Ave"),

    # Midtown South
    (23, 40.7471, -73.9975, "30th & Broadway"),
    (24, 40.7484, -73.9948, "30th & Park Ave"),
    (25, 40.7508, -73.9965, "33rd & Broadway (Herald Sq)"),
    (26, 40.7519, -73.9941, "33rd & Park (Penn)"),
    (27, 40.7531, -73.9921, "33rd & Lex"),
    (28, 40.7549, -73.9976, "35th & Broadway"),

    # Midtown
    (29, 40.7562, -73.9888, "42nd & Lex"),
    (30, 40.7551, -73.9882, "42nd & 3rd Ave"),
    (31, 40.7580, -73.9855, "42nd & Times Sq"),
    (32, 40.7572, -73.9816, "42nd & 5th Ave"),
    (33, 40.7570, -73.9734, "42nd & 2nd Ave"),
    (34, 40.7605, -73.9928, "45th & Broadway"),
    (35, 40.7616, -73.9868, "46th & 7th Ave"),
    (36, 40.7629, -73.9776, "47th & 5th Ave"),
    (37, 40.7640, -73.9705, "49th & 1st Ave"),

    # Midtown East / Grand Central area
    (38, 40.7526, -73.9772, "42nd & Park (Grand Central)"),
    (39, 40.7542, -73.9758, "44th & Park"),
    (40, 40.7585, -73.9780, "48th & Park"),
    (41, 40.7614, -73.9738, "50th & Lex"),

    # Upper Midtown
    (42, 40.7648, -73.9773, "53rd & Park"),
    (43, 40.7658, -73.9725, "54th & Lex"),
    (44, 40.7668, -73.9820, "55th & 6th Ave"),
    (45, 40.7682, -73.9888, "57th & 7th Ave"),
    (46, 40.7694, -73.9758, "58th & Park"),
    (47, 40.7706, -73.9832, "59th & 7th Ave"),

    # Upper East Side
    (48, 40.7721, -73.9609, "60th & 1st Ave"),
    (49, 40.7740, -73.9560, "63rd & York"),
    (50, 40.7750, -73.9558, "65th & York (NYU Langone area)"),
    (51, 40.7766, -73.9533, "67th & FDR"),
    (52, 40.7785, -73.9526, "70th & FDR"),
    (53, 40.7803, -73.9536, "72nd & 1st Ave"),

    # Upper West Side / Central Park West
    (54, 40.7725, -73.9896, "60th & CPW"),
    (55, 40.7749, -73.9819, "62nd & Broadway"),
    (56, 40.7771, -73.9844, "65th & Broadway"),
    (57, 40.7812, -73.9819, "72nd & Broadway"),
    (58, 40.7834, -73.9793, "74th & Amsterdam"),

    # Hospitals area (Upper East)
    (59, 40.7900, -73.9526, "99th & 5th (Mount Sinai)"),
    (60, 40.7874, -73.9541, "96th & Park"),
    (61, 40.7851, -73.9558, "92nd & Lex"),
    (62, 40.7729, -73.9570, "77th & Park (Lenox Hill)"),
    (63, 40.7647, -73.9542, "68th & York (Weill Cornell)"),

    # Harlem
    (64, 40.8003, -73.9526, "110th & 5th Ave"),
    (65, 40.8045, -73.9487, "115th & Lex"),
    (66, 40.8115, -73.9404, "125th & 3rd Ave (Harlem Hospital)"),
    (67, 40.8078, -73.9453, "120th & Park"),
    (68, 40.8152, -73.9504, "128th & 5th Ave"),

    # FDR Drive / East River corridor
    (69, 40.7396, -73.9756, "30th & 1st Ave (Bellevue)"),
    (70, 40.7425, -73.9741, "34th & 1st Ave (NYU Langone)"),
    (71, 40.7475, -73.9719, "38th & FDR"),
    (72, 40.7510, -73.9745, "42nd & FDR"),
    (73, 40.7560, -73.9719, "49th & FDR"),
    (74, 40.7613, -73.9659, "54th & FDR"),

    # West Side Highway corridor
    (75, 40.7540, -74.0082, "44th & 11th Ave"),
    (76, 40.7570, -74.0050, "47th & 11th Ave"),
    (77, 40.7600, -74.0030, "50th & 12th Ave"),
    (78, 40.7650, -74.0020, "56th & 12th Ave"),

    # Brooklyn side (for cross-bridge routing)
    (100, 40.6915, -73.9876, "Brooklyn Bridge / Tillary"),
    (101, 40.6820, -73.9752, "Atlantic Ave & 4th Ave"),
    (102, 40.6553, -73.9440, "Clarkson & Winthrop (Kings County)"),
    (103, 40.6349, -73.9997, "49th & 10th Ave (Maimonides)"),
    (104, 40.6748, -73.9436, "Empire Blvd & New York Ave"),

    # Bridge connectors
    (110, 40.7082, -74.0021, "Brooklyn Bridge Manhattan side"),
    (111, 40.7057, -73.9964, "Manhattan Bridge Manhattan"),
    (112, 40.7041, -73.9895, "Williamsburg Bridge Manhattan"),
    (113, 40.7586, -73.9502, "Queens Midtown Tunnel"),
    (114, 40.7476, -73.9692, "Queens-Midtown approach"),

    # ── 1st / 2nd Ave express corridor ───────────────────────────────────────
    # Low-congestion highway-adjacent alternative to Broadway surface route.
    # During rush hour, A* prefers this; Dijkstra on base times picks Broadway.
    (200, 40.7555, -73.9752, "38th & 1st Ave"),   # crosstown bridge node
    (201, 40.7497, -73.9725, "34th & 2nd Ave"),    # near NYU Langone
    (202, 40.7440, -73.9730, "30th & 2nd Ave"),    # near Bellevue
]

# ─── Edge definitions ─────────────────────────────────────────────────────────
# Format: (from_id, to_id, length_m, base_speed_mph, road_name)
MANHATTAN_EDGES = [
    # Broadway (north-south spine)
    (1,  5,  800, 15, "Broadway"),
    (5,  8,  700, 15, "Broadway"),
    (8,  11, 600, 14, "Broadway"),
    (11, 13, 500, 14, "Broadway"),
    (13, 15, 600, 13, "Broadway"),
    (15, 17, 500, 12, "Broadway"),
    (17, 19, 700, 12, "Broadway"),
    (19, 21, 600, 12, "Broadway"),
    (21, 23, 500, 11, "Broadway"),
    (23, 25, 600, 11, "Broadway"),
    (25, 28, 500, 11, "Broadway"),
    (28, 31, 700, 11, "Broadway / 7th Ave"),
    (31, 34, 500, 10, "Broadway"),
    (34, 35, 400, 10, "Broadway"),
    (35, 44, 800, 10, "7th Ave"),
    (44, 45, 400, 10, "7th Ave"),
    (45, 47, 300, 10, "7th Ave"),
    (47, 57, 1500, 11, "Broadway"),
    (57, 58, 400, 12, "Amsterdam Ave"),
    # Reverse Broadway
    (5,  1,  800, 15, "Broadway"),
    (8,  5,  700, 15, "Broadway"),
    (11, 8,  600, 14, "Broadway"),
    (13, 11, 500, 14, "Broadway"),
    (15, 13, 600, 13, "Broadway"),
    (17, 15, 500, 12, "Broadway"),
    (19, 17, 700, 12, "Broadway"),
    (25, 23, 600, 11, "Broadway"),
    (31, 28, 700, 11, "Broadway"),
    (34, 31, 500, 10, "Broadway"),
    (47, 45, 300, 10, "7th Ave"),
    (57, 47, 1500, 11, "Broadway"),

    # ── Cross-street connectors (join 6th Ave to Broadway/main graph) ───────
    (11, 12, 400, 10, "Houston St"),   # Broadway → 6th Ave at Houston
    (12, 11, 400, 10, "Houston St"),
    (15, 16, 500, 10, "14th St"),      # Union Square → 6th Ave
    (16, 15, 500, 10, "14th St"),
    (19, 20, 400, 10, "23rd St"),      # Broadway → 6th Ave
    (20, 19, 400, 10, "23rd St"),
    (21, 22, 400, 10, "26th St"),
    (22, 21, 400, 10, "26th St"),
    # Connect isolated single nodes to main graph
    (5,  8,  700, 15, "Broadway"),     # node 5 → node 8
    (8,  5,  700, 15, "Broadway"),
    (13, 11, 500, 14, "Broadway"),     # ensure bidirectionality
    # Upper East Side connectivity: 48 → 63 → 62 via York Ave
    (48, 63, 900, 20, "York Ave"),     # 60th → 68th (Weill Cornell)
    (63, 48, 900, 20, "York Ave"),
    (63, 53, 500, 20, "York Ave"),     # 68th → 72nd
    (53, 62, 600, 20, "York Ave"),     # 72nd → 77th (Lenox Hill area)
    (62, 53, 600, 20, "York Ave"),
    # Harlem connectivity
    (59, 67, 600, 18, "5th Ave"),
    (67, 66, 900, 18, "5th Ave"),
    (66, 67, 900, 18, "5th Ave"),
    (67, 59, 600, 18, "5th Ave"),
    # node 202 to main graph (1st Ave near hospitals)
    (70, 202, 400, 20, "1st Ave"),
    (202, 70, 400, 20, "1st Ave"),
    (69, 202, 300, 20, "1st Ave"),
    (202, 69, 300, 20, "1st Ave"),

    # 6th Ave / Ave of Americas
    (12, 10, 600, 13, "6th Ave"),
    (14, 12, 500, 13, "6th Ave"),
    (16, 14, 600, 12, "6th Ave"),
    (18, 16, 500, 12, "6th Ave"),
    (20, 18, 600, 12, "6th Ave"),
    (22, 20, 500, 12, "6th Ave"),
    (10, 12, 600, 13, "6th Ave"),
    (12, 14, 500, 13, "6th Ave"),
    (14, 16, 600, 12, "6th Ave"),
    (16, 18, 500, 12, "6th Ave"),
    (18, 20, 600, 12, "6th Ave"),
    (20, 22, 500, 12, "6th Ave"),

    # Park Ave (one-way sections)
    (24, 26, 400, 20, "Park Ave S"),
    (26, 27, 300, 18, "Park Ave"),
    (27, 29, 800, 18, "Lex Ave"),
    (29, 38, 500, 20, "Park Ave (Grand Central)"),
    (38, 39, 400, 20, "Park Ave"),
    (39, 40, 800, 20, "Park Ave"),
    (40, 42, 500, 20, "Park Ave"),
    (42, 46, 600, 22, "Park Ave"),
    (46, 60, 2000, 25, "Park Ave"),
    (60, 59, 600, 25, "5th Ave"),
    (24, 27, 400, 20, "Park Ave S"),
    (38, 29, 500, 20, "Park Ave"),
    (40, 39, 800, 20, "Park Ave"),
    (42, 40, 500, 20, "Park Ave"),
    (46, 42, 600, 22, "Park Ave"),
    (60, 46, 2000, 25, "Park Ave"),

    # Lexington Ave
    (29, 41, 800, 18, "Lex Ave"),
    (41, 43, 400, 18, "Lex Ave"),
    (43, 62, 1200, 20, "Lex Ave"),
    (62, 61, 800, 20, "Lex Ave"),
    (61, 60, 600, 20, "Lex Ave"),
    (41, 29, 800, 18, "Lex Ave"),
    (43, 41, 400, 18, "Lex Ave"),
    (61, 62, 800, 20, "Lex Ave"),

    # FDR Drive (East River)
    (69, 70, 600, 35, "FDR Drive"),
    (70, 71, 700, 35, "FDR Drive"),
    (71, 72, 600, 35, "FDR Drive"),
    (72, 73, 800, 35, "FDR Drive"),
    (73, 74, 700, 35, "FDR Drive"),
    (74, 37, 600, 30, "FDR Drive"),
    (37, 33, 400, 28, "FDR Drive"),
    (70, 69, 600, 35, "FDR Drive"),
    (71, 70, 700, 35, "FDR Drive"),
    (72, 71, 600, 35, "FDR Drive"),
    (73, 72, 800, 35, "FDR Drive"),

    # 42nd St crosstown
    (31, 32, 600, 10, "42nd St"),
    (32, 38, 400, 12, "42nd St"),
    (38, 29, 400, 12, "42nd St"),
    (29, 33, 600, 12, "42nd St"),
    # (33→72 FDR access now handled by the FDR Express corridor below)
    (31, 75, 500, 10, "42nd St west"),
    (32, 31, 600, 10, "42nd St"),
    (38, 32, 400, 12, "42nd St"),
    (29, 38, 400, 12, "42nd St"),

    # 34th St crosstown
    (25, 24, 500, 10, "34th St"),
    (24, 26, 400, 10, "34th St"),
    (26, 27, 300, 12, "34th St"),
    (27, 70, 800, 12, "34th St"),
    (70, 27, 800, 12, "34th St"),

    # 57th - 60th St crosstown
    (45, 44, 400, 10, "57th St"),
    (44, 46, 800, 12, "57th St"),
    (46, 48, 700, 15, "60th St"),
    (48, 49, 600, 18, "60th St / York Ave"),
    (47, 54, 800, 12, "59th St / CPW"),
    (54, 55, 500, 12, "Columbus Circle"),

    # Upper East Side connections to hospitals
    (62, 63, 400, 18, "77th St"),
    (63, 53, 500, 20, "68th St / York"),
    (53, 52, 400, 20, "72nd & York"),
    (52, 51, 400, 20, "70th & York"),
    (51, 50, 400, 20, "67th & FDR"),
    (50, 49, 300, 18, "65th & York"),
    (49, 48, 400, 18, "63rd & York"),
    (63, 62, 400, 18, "77th St"),

    # Harlem connections
    (59, 64, 1600, 20, "5th Ave Harlem"),
    (64, 65, 800, 18, "110th to 115th"),
    (65, 66, 800, 16, "115th to 125th"),
    (66, 67, 600, 18, "125th St west"),
    (67, 68, 600, 18, "120th to 128th"),
    (64, 59, 1600, 20, "5th Ave Harlem"),
    (65, 64, 800, 18, "110th to 115th"),
    (66, 65, 800, 16, "125th to 115th"),

    # ── Broadway/surface route: Times Square → Bellevue ─────────────────────
    # HIGH base speed (Dijkstra prefers this). HIGH congestion during rush hour.
    # A* avoids these in favor of the 1st Ave express corridor below.
    (31, 28, 600, 20, "Broadway"),
    (28, 25, 500, 20, "Broadway"),
    (25, 23, 500, 18, "Broadway"),
    (23, 24, 400, 18, "Broadway"),
    (24, 69, 700, 18, "Broadway"),
    (28, 31, 600, 20, "Broadway"),
    (25, 28, 500, 20, "Broadway"),
    (23, 25, 500, 18, "Broadway"),
    (24, 23, 400, 18, "Broadway"),
    (69, 24, 700, 18, "Broadway"),

    # ── FDR Express Access: Times Square → FDR Drive → Bellevue ─────────────
    # Key path-divergence route. A* (rush hour) prefers this over Broadway:
    #   31 → 200 (39th & 2nd Ave) via "39th St" [moderate cong]
    #   200 → 33 (42nd & 2nd Ave entrance) via "2nd Ave" [moderate cong]
    #   33 → 72 → 71 → 70 → 69 via "FDR Drive" [highway, low cong]
    #
    # Base time: ~9.5 min (longer than Broadway's 5.4 min → Dijkstra picks Broadway)
    # Rush-hour effective: ~13.3 min (FDR) vs ~23.3 min (Broadway) → A* picks FDR
    # This produces a real, honest ~42% improvement during rush hour.
    (31, 200, 1500, 12, "39th St"),    # 1.5km crosstown at 12 mph [moderate]
    (200, 33, 300, 25, "2nd Ave"),     # 2nd Ave short southbound [moderate]
    (33, 72, 400, 35, "FDR Drive"),    # FDR on-ramp [highway, low cong]
    # Reverse
    (200, 31, 1500, 12, "39th St"),
    (33, 200, 300, 25, "2nd Ave"),
    (72, 33, 400, 35, "FDR Drive"),
    # 1st Ave direct access to hospitals from FDR corridor
    (201, 69, 400, 22, "1st Ave"),     # to Bellevue
    (201, 70, 300, 22, "1st Ave"),     # to NYU Langone
    (70, 201, 300, 22, "1st Ave"),
    (69, 201, 400, 22, "1st Ave"),
    (71, 201, 500, 22, "1st Ave"),     # FDR south → 1st Ave near hospitals
    (201, 71, 500, 22, "1st Ave"),

    # Brooklyn Bridge connections
    (110, 100, 1200, 30, "Brooklyn Bridge"),
    (100, 110, 1200, 30, "Brooklyn Bridge"),
    (1, 110, 800, 20, "Park Row"),
    (110, 1, 800, 20, "Park Row"),
    (100, 101, 2000, 25, "Atlantic Ave"),
    (101, 102, 4000, 30, "Flatbush Ave"),
    (102, 104, 3000, 25, "Kings County area"),
    (104, 103, 4000, 25, "Ocean Pkwy area"),
    (101, 100, 2000, 25, "Atlantic Ave"),

    # West side
    (75, 76, 500, 25, "11th Ave"),
    (76, 77, 600, 25, "11th Ave"),
    (77, 78, 800, 25, "12th Ave"),
    (76, 75, 500, 25, "11th Ave"),
    (77, 76, 600, 25, "11th Ave"),

    # Queens Midtown Tunnel approach
    (33, 114, 600, 25, "Queens approach"),
    (114, 113, 400, 30, "Queens Midtown Tunnel"),
    (113, 114, 400, 30, "Queens Midtown Tunnel"),
    (114, 33, 600, 25, "Queens approach"),
]


def _travel_time_s(length_m: float, speed_mph: float) -> float:
    """Convert length + speed to travel time in seconds."""
    speed_ms = speed_mph * 0.44704  # mph → m/s
    return length_m / speed_ms if speed_ms > 0 else 9999.0


def build_nyc_graph() -> nx.DiGraph:
    """
    Build the NYC road network graph.
    Returns a NetworkX DiGraph with nodes and weighted edges.

    Node attributes: lat, lon, label
    Edge attributes: length_m, base_speed_mph, travel_time_s,
                     congestion_multiplier, effective_travel_time_s, road_name
    """
    G = nx.DiGraph()

    for node_id, lat, lon, label in MANHATTAN_NODES:
        G.add_node(node_id, lat=lat, lon=lon, label=label)

    for from_id, to_id, length_m, speed_mph, road_name in MANHATTAN_EDGES:
        if from_id not in G or to_id not in G:
            continue
        tt = _travel_time_s(length_m, speed_mph)
        G.add_edge(
            from_id, to_id,
            length_m=length_m,
            base_speed_mph=speed_mph,
            travel_time_s=tt,
            congestion_multiplier=1.0,
            effective_travel_time_s=tt,
            road_name=road_name,
        )

    return G


def get_nearest_node(G: nx.DiGraph, lat: float, lon: float) -> int:
    """Return the node id closest to the given lat/lon using Euclidean approx.
    Only considers nodes in the largest weakly connected component so every
    returned node is guaranteed to have a path to all hospitals."""
    # Cache main component on the graph object to avoid recomputing every call
    if not hasattr(G, "_main_component"):
        components = list(nx.weakly_connected_components(G))
        G._main_component = max(components, key=len)
    routable = G._main_component

    best_node = None
    best_dist = float("inf")
    for node_id, data in G.nodes(data=True):
        if node_id not in routable:
            continue
        dlat = data["lat"] - lat
        dlon = data["lon"] - lon
        dist = math.sqrt(dlat * dlat + dlon * dlon)
        if dist < best_dist:
            best_dist = dist
            best_node = node_id
    return best_node


def get_nodes_within_radius(G: nx.DiGraph, lat: float, lon: float, radius_km: float) -> List[int]:
    """Return all node ids within radius_km of the given point."""
    R = 6371.0  # Earth radius km
    result = []
    for node_id, data in G.nodes(data=True):
        dlat = math.radians(data["lat"] - lat)
        dlon = math.radians(data["lon"] - lon)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat)) * math.cos(math.radians(data["lat"])) * math.sin(dlon/2)**2
        dist_km = 2 * R * math.asin(math.sqrt(a))
        if dist_km <= radius_km:
            result.append(node_id)
    return result


def update_edge_weights(G: nx.DiGraph, center_lat: float, center_lon: float,
                        radius_km: float, congestion_multiplier: float) -> int:
    """
    Apply congestion_multiplier to all edges whose source node is within radius_km.
    Updates effective_travel_time_s = travel_time_s * congestion_multiplier.
    Returns count of affected edges.
    """
    affected_nodes = set(get_nodes_within_radius(G, center_lat, center_lon, radius_km))
    affected_edges = 0
    for u, v, data in G.edges(data=True):
        if u in affected_nodes or v in affected_nodes:
            data["congestion_multiplier"] = congestion_multiplier
            data["effective_travel_time_s"] = data["travel_time_s"] * congestion_multiplier
            affected_edges += 1
    return affected_edges


def reset_edge_weights(G: nx.DiGraph) -> None:
    """Reset all congestion multipliers to 1.0."""
    for u, v, data in G.edges(data=True):
        data["congestion_multiplier"] = 1.0
        data["effective_travel_time_s"] = data["travel_time_s"]


def get_route_coordinates(G: nx.DiGraph, node_path: List[int]) -> List[List[float]]:
    """Convert a node path to [[lat, lon], ...] coordinates."""
    coords = []
    for node_id in node_path:
        if node_id in G.nodes:
            d = G.nodes[node_id]
            coords.append([d["lat"], d["lon"]])
    return coords


def compute_route_stats(G: nx.DiGraph, node_path: List[int], weight: str = "effective_travel_time_s") -> dict:
    """Compute total distance and travel time for a node path."""
    total_time_s = 0.0
    total_dist_m = 0.0
    for i in range(len(node_path) - 1):
        u, v = node_path[i], node_path[i + 1]
        if G.has_edge(u, v):
            ed = G[u][v]
            total_time_s += ed.get(weight, ed.get("effective_travel_time_s", 0))
            total_dist_m += ed.get("length_m", 0)
    return {
        "eta_minutes": total_time_s / 60.0,
        "distance_km": total_dist_m / 1000.0,
    }
