"use client";

import "leaflet/dist/leaflet.css";

import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";

import type { GeoDatum } from "@/types";

export default function GeoMap({
  points,
}: {
  points: (GeoDatum & { position: [number, number] })[];
}) {
  return (
    <MapContainer
      center={[20, 0]}
      zoom={2}
      scrollWheelZoom={false}
      style={{ height: "18rem", width: "100%" }}
      className="rounded-lg border border-slate-800"
    >
      <TileLayer
        attribution="&copy; OpenStreetMap contributors"
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {points.map((point) => (
        <CircleMarker
          key={point.country}
          center={point.position}
          radius={6 + Math.min(point.count, 20)}
          pathOptions={{ color: "#38bdf8", fillColor: "#0ea5e9", fillOpacity: 0.45 }}
        >
          <Popup>
            {point.country}: {point.count} indicators · avg score {point.avgScore.toFixed(0)}
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
