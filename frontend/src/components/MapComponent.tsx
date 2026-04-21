'use client';

import { useEffect, useRef } from 'react';
import {
  MapContainer,
  TileLayer,
  Polyline,
  Marker,
  CircleMarker,
  useMapEvents,
  Circle,
  Tooltip as LeafletTooltip,
} from 'react-leaflet';
import L from 'leaflet';
import type { LatLon, Hospital, RouteSegment } from '@/types';

// Fix Leaflet default icon issue in Next.js
if (typeof window !== 'undefined') {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  delete (L.Icon.Default.prototype as any)._getIconUrl;
  L.Icon.Default.mergeOptions({
    iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png',
    iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png',
    shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png',
  });
}

// Custom incident marker (pulsing red)
const incidentIcon = typeof window !== 'undefined'
  ? L.divIcon({
      className: '',
      html: `
        <div style="position:relative;width:32px;height:32px;">
          <div style="
            position:absolute;top:50%;left:50%;
            width:32px;height:32px;
            transform:translate(-50%,-50%);
            border-radius:50%;
            background:rgba(239,68,68,0.25);
            animation:incidentPulse 1.5s ease-out infinite;
          "></div>
          <div style="
            position:absolute;top:50%;left:50%;
            width:16px;height:16px;
            transform:translate(-50%,-50%);
            border-radius:50%;
            background:#ef4444;
            border:2px solid #fff;
            box-shadow:0 0 8px rgba(239,68,68,0.8);
          "></div>
        </div>
      `,
      iconSize: [32, 32],
      iconAnchor: [16, 16],
    })
  : null;

// Hospital icon factory
function makeHospitalIcon(selected: boolean) {
  if (typeof window === 'undefined') return L.divIcon({ className: '' });
  const bg = selected ? '#22c55e' : '#3b82f6';
  const shadow = selected ? 'rgba(34,197,94,0.6)' : 'rgba(59,130,246,0.4)';
  return L.divIcon({
    className: '',
    html: `
      <div style="
        width:22px;height:22px;
        border-radius:4px;
        background:${bg};
        border:2px solid #fff;
        display:flex;align-items:center;justify-content:center;
        box-shadow:0 0 6px ${shadow};
        font-size:12px;font-weight:bold;color:#fff;
      ">H</div>
    `,
    iconSize: [22, 22],
    iconAnchor: [11, 11],
  });
}

// Map click handler component
function MapClickHandler({ onClick }: { onClick: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      onClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

// Route legend
function RouteLegend({ hasOriginal, hasOptimized, hasRerouted }: { hasOriginal: boolean; hasOptimized: boolean; hasRerouted: boolean }) {
  if (!hasOriginal && !hasOptimized) return null;
  return (
    <div
      className="map-legend absolute bottom-8 right-2 z-[1000] text-xs space-y-1.5"
      style={{ minWidth: 160 }}
    >
      <div className="text-text-muted text-xs uppercase tracking-wider font-semibold mb-1">Route Legend</div>
      {hasOriginal && (
        <div className="flex items-center gap-2">
          <div style={{ width: 24, height: 3, background: '#3b82f6', borderRadius: 2, opacity: 0.8 }} />
          <span className="text-text-secondary">Static (Dijkstra)</span>
        </div>
      )}
      {hasOptimized && !hasRerouted && (
        <div className="flex items-center gap-2">
          <div style={{ width: 24, height: 4, background: '#22c55e', borderRadius: 2 }} />
          <span className="text-text-secondary">AI A* Optimal</span>
        </div>
      )}
      {hasRerouted && (
        <div className="flex items-center gap-2">
          <div style={{ width: 24, height: 4, background: '#f97316', borderRadius: 2 }} />
          <span className="text-warning font-semibold">Rerouted</span>
        </div>
      )}
      <div className="flex items-center gap-2">
        <div style={{ width: 12, height: 12, background: '#ef4444', borderRadius: '50%' }} />
        <span className="text-text-secondary">Incident</span>
      </div>
      <div className="flex items-center gap-2">
        <div style={{ width: 12, height: 12, background: '#22c55e', borderRadius: 3 }} />
        <span className="text-text-secondary">Best Hospital</span>
      </div>
    </div>
  );
}

interface MapComponentProps {
  incident: LatLon | null;
  hospitals: Hospital[];
  selectedHospital: Hospital | null;
  originalRoute: RouteSegment | null;
  optimizedRoute: RouteSegment | null;
  reroutedRoute: RouteSegment | null;
  trafficSpike: { lat: number; lon: number; radius_km: number } | null;
  onMapClick: (lat: number, lon: number) => void;
}

export default function MapComponent({
  incident,
  hospitals,
  selectedHospital,
  originalRoute,
  optimizedRoute,
  reroutedRoute,
  trafficSpike,
  onMapClick,
}: MapComponentProps) {
  const hasRerouted = reroutedRoute !== null;

  return (
    <div className="relative w-full h-full">
      <MapContainer
        center={[40.7589, -73.9851]}
        zoom={13}
        style={{ width: '100%', height: '100%', background: '#0a0e1a' }}
        zoomControl={false}
      >
        {/* Dark CartoDB tiles */}
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
          maxZoom={19}
        />

        <MapClickHandler onClick={onMapClick} />

        {/* Dijkstra baseline (blue dashed) */}
        {originalRoute && originalRoute.coordinates.length > 1 && (
          <Polyline
            positions={originalRoute.coordinates as [number, number][]}
            pathOptions={{
              color: '#3b82f6',
              weight: 4,
              opacity: 0.65,
              dashArray: '8, 6',
            }}
          />
        )}

        {/* A* optimized route (green solid) — hidden if rerouted */}
        {optimizedRoute && !hasRerouted && optimizedRoute.coordinates.length > 1 && (
          <Polyline
            positions={optimizedRoute.coordinates as [number, number][]}
            pathOptions={{
              color: '#22c55e',
              weight: 5,
              opacity: 0.9,
            }}
          />
        )}

        {/* Rerouted route (orange) */}
        {reroutedRoute && reroutedRoute.coordinates.length > 1 && (
          <Polyline
            positions={reroutedRoute.coordinates as [number, number][]}
            pathOptions={{
              color: '#f97316',
              weight: 5,
              opacity: 0.95,
            }}
          />
        )}

        {/* Traffic spike radius */}
        {trafficSpike && (
          <Circle
            center={[trafficSpike.lat, trafficSpike.lon]}
            radius={trafficSpike.radius_km * 1000}
            pathOptions={{
              color: '#ef4444',
              fillColor: '#ef4444',
              fillOpacity: 0.12,
              weight: 2,
              opacity: 0.7,
              dashArray: '6, 4',
            }}
          >
            <LeafletTooltip sticky>Traffic Spike Zone</LeafletTooltip>
          </Circle>
        )}

        {/* Hospital markers */}
        {hospitals.map((h) => {
          const isSelected = selectedHospital?.id === h.id;
          const icon = makeHospitalIcon(isSelected);
          return (
            <Marker key={h.id} position={[h.lat, h.lon]} icon={icon}>
              <LeafletTooltip>
                <div className="text-xs">
                  <div className="font-bold">{h.name}</div>
                  {h.rank && <div>Rank #{h.rank}</div>}
                  {h.eta_minutes && <div>ETA: {Math.round(h.eta_minutes)} min</div>}
                  <div>Load: {Math.round(h.load_score * 100)}%</div>
                </div>
              </LeafletTooltip>
            </Marker>
          );
        })}

        {/* Incident marker */}
        {incident && incidentIcon && (
          <Marker position={[incident.lat, incident.lon]} icon={incidentIcon}>
            <LeafletTooltip>
              <div className="text-xs font-bold text-red-600">Emergency Incident</div>
            </LeafletTooltip>
          </Marker>
        )}
      </MapContainer>

      {/* Legend overlay */}
      <RouteLegend
        hasOriginal={!!originalRoute}
        hasOptimized={!!optimizedRoute}
        hasRerouted={hasRerouted}
      />

      {/* Click hint */}
      {!incident && (
        <div className="absolute top-3 left-1/2 -translate-x-1/2 z-[1000] bg-surface/90 border border-border rounded-full px-4 py-1.5 text-xs text-text-secondary backdrop-blur-sm pointer-events-none">
          Click anywhere on the map to place an incident
        </div>
      )}
    </div>
  );
}
