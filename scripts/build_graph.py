"""
Build NYC Road Network Graph
==============================
Usage:
    python scripts/build_graph.py              # Use built-in synthetic graph
    python scripts/build_graph.py --use-osm    # Download from OpenStreetMap

OSM source: https://download.geofabrik.de/north-america/us/new-york.html

The OSMnx approach (with --use-osm):
  - Downloads Manhattan drive network
  - Converts to NetworkX DiGraph
  - Saves to data/processed/nyc_graph.pkl

Without --use-osm:
  - Uses the built-in 120-node synthetic Manhattan graph from graph_builder.py
  - Saves stats only (graph is always built in-memory by backend)
"""
import argparse
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))


def build_osm():
    try:
        import osmnx as ox
        print("Downloading Manhattan drive network from OpenStreetMap …")
        print("(This may take 2-5 minutes on first run)")
        G_osm = ox.graph_from_place("Manhattan, New York, USA", network_type="drive")
        G_nx = ox.convert.to_digraph(G_osm, weight="travel_time")
        out = ROOT / "data" / "processed" / "nyc_graph.pkl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "wb") as f:
            pickle.dump(G_nx, f)
        print(f"OSM graph saved: {G_nx.number_of_nodes()} nodes, {G_nx.number_of_edges()} edges → {out}")
    except ImportError:
        print("osmnx not installed. Run: pip install osmnx")
        print("Falling back to synthetic graph …")
        build_synthetic()


def build_synthetic():
    from services.graph_builder import build_nyc_graph
    G = build_nyc_graph()
    print(f"Synthetic graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    print("Coverage: Manhattan island + key Brooklyn hospitals")
    print("Edge data: length_m, base_speed_mph, travel_time_s, congestion_multiplier")
    print("\nNote: This graph is built in-memory by the backend — no file save needed.")


def main():
    parser = argparse.ArgumentParser(description="Build NYC road network graph")
    parser.add_argument("--use-osm", action="store_true", help="Download from OpenStreetMap")
    args = parser.parse_args()

    if args.use_osm:
        build_osm()
    else:
        build_synthetic()


if __name__ == "__main__":
    main()
