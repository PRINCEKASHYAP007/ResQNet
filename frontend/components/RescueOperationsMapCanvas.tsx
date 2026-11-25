"use client";

import { useEffect, useRef } from "react";
import type { Map as LeafletMap, LayerGroup } from "leaflet";
import type { RescueTeam, TeamType, TeamStatus } from "@/lib/api";

interface RescueOperationsMapCanvasProps {
  teams: RescueTeam[];
  selectedTeamId: number | null;
  onSelectTeam: (team: RescueTeam) => void;
  filteredTeamType: string;
}

export function isValidCoordinate(lat: unknown, lon: unknown): lat is number {
  if (typeof lat !== "number" || typeof lon !== "number") return false;
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return false;
  if (lat < -90 || lat > 90) return false;
  if (lon < -180 || lon > 180) return false;
  if (lat === 0 && lon === 0) return false; // Defensively exclude (0,0)
  return true;
}

function readableTeamType(type: TeamType): string {
  switch (type) {
    case "search_and_rescue":
      return "Search & Rescue";
    case "medical":
      return "Medical";
    case "fire":
      return "Fire";
    case "water_rescue":
      return "Water Rescue";
    case "logistics":
      return "Logistics";
    case "general":
    default:
      return "General Response";
  }
}

function readableStatus(status: TeamStatus): string {
  switch (status) {
    case "available":
      return "Available";
    case "deployed":
      return "Deployed";
    case "off_duty":
      return "Off duty";
    default:
      return status;
  }
}

function getVehicleSvg(type: TeamType): string {
  switch (type) {
    case "fire":
      // Red fire engine with ladder, beacon and hose details
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <circle cx="21" cy="4" r="1.75" fill="#f59e0b" />
          <rect x="7" y="5" width="16" height="2.5" rx="0.5" fill="#f8fafc" stroke="#475569" stroke-width="0.5"/>
          <line x1="10" y1="5" x2="10" y2="7.5" stroke="#475569" stroke-width="0.75"/>
          <line x1="14" y1="5" x2="14" y2="7.5" stroke="#475569" stroke-width="0.75"/>
          <line x1="18" y1="5" x2="18" y2="7.5" stroke="#475569" stroke-width="0.75"/>
          <path d="M4 9 H20 V22 H4 Z" fill="#dc2626"/>
          <path d="M20 12 H27 L28 17 V22 H20 Z" fill="#ef4444"/>
          <path d="M21 13.5 H25 L26 17 H21 Z" fill="#bae6fd"/>
          <line x1="6" y1="15" x2="18" y2="15" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="2 1"/>
          <rect x="6" y="17" width="5" height="4" rx="0.5" fill="#b91c1c"/>
          <circle cx="9" cy="23" r="3.5" fill="#1e293b"/>
          <circle cx="9" cy="23" r="1.5" fill="#94a3b8"/>
          <circle cx="24" cy="23" r="3.5" fill="#1e293b"/>
          <circle cx="24" cy="23" r="1.5" fill="#94a3b8"/>
        </svg>
      `;
    case "medical":
      // White ambulance with prominent red cross
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="14" y="5" width="4" height="2.5" rx="1" fill="#ef4444"/>
          <path d="M4 8.5 H19 V22 H4 Z" fill="#ffffff" stroke="#94a3b8" stroke-width="0.8"/>
          <path d="M19 11.5 H26 L28 16 V22 H19 Z" fill="#f8fafc" stroke="#94a3b8" stroke-width="0.8"/>
          <path d="M20 13 H24.5 L26 16 H20 Z" fill="#38bdf8"/>
          <path d="M10 11.5 H13 V14 H15.5 V17 H13 V19.5 H10 V17 H7.5 V14 H10 Z" fill="#dc2626"/>
          <circle cx="9" cy="23" r="3.5" fill="#1e293b"/>
          <circle cx="9" cy="23" r="1.5" fill="#cbd5e1"/>
          <circle cx="24" cy="23" r="3.5" fill="#1e293b"/>
          <circle cx="24" cy="23" r="1.5" fill="#cbd5e1"/>
        </svg>
      `;
    case "search_and_rescue":
      // Orange rescue jeep with 4x4 rugged body and searchlights
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <circle cx="10" cy="5.5" r="1.25" fill="#fef08a"/>
          <circle cx="14" cy="5.5" r="1.25" fill="#fef08a"/>
          <circle cx="18" cy="5.5" r="1.25" fill="#fef08a"/>
          <line x1="8" y1="7" x2="20" y2="7" stroke="#334155" stroke-width="1.5"/>
          <path d="M4 16 L8 9 H20 L24 15 L28 16.5 V21 H4 Z" fill="#ea580c"/>
          <path d="M9 10.5 H13.5 V15 H7.5 Z" fill="#bae6fd"/>
          <path d="M15 10.5 H19.5 L22.5 15 H15 Z" fill="#bae6fd"/>
          <rect x="2" y="13" width="3" height="6" rx="1.5" fill="#334155"/>
          <circle cx="9" cy="22" r="4.25" fill="#1e293b"/>
          <circle cx="9" cy="22" r="2" fill="#f97316"/>
          <circle cx="24" cy="22" r="4.25" fill="#1e293b"/>
          <circle cx="24" cy="22" r="2" fill="#f97316"/>
        </svg>
      `;
    case "water_rescue":
      // Blue rescue boat with pilot cabin and water waves
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <path d="M11 9 H18 L20 15 H10 Z" fill="#f8fafc" stroke="#0284c7" stroke-width="0.75"/>
          <rect x="12" y="11" width="5" height="3" rx="0.5" fill="#38bdf8"/>
          <line x1="14" y1="6" x2="14" y2="9" stroke="#475569" stroke-width="1"/>
          <path d="M4 15 H24 L29 18 L25 22 H7 L4 18 Z" fill="#0284c7"/>
          <circle cx="16" cy="18.5" r="2.5" fill="#ea580c"/>
          <circle cx="16" cy="18.5" r="1.25" fill="#ffffff"/>
          <path d="M2 24.5 Q5 23 8 24.5 T14 24.5 T20 24.5 T26 24.5 T31 24.5" fill="none" stroke="#38bdf8" stroke-width="1.8" stroke-linecap="round"/>
        </svg>
      `;
    case "logistics":
      // Teal supply truck with cargo container and delivery lines
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="3" y="8" width="17" height="13" rx="1" fill="#0d9488" stroke="#042f2e" stroke-width="0.5"/>
          <line x1="7" y1="9" x2="7" y2="20" stroke="#14b8a6" stroke-width="1"/>
          <line x1="11" y1="9" x2="11" y2="20" stroke="#14b8a6" stroke-width="1"/>
          <line x1="15" y1="9" x2="15" y2="20" stroke="#14b8a6" stroke-width="1"/>
          <path d="M20 12 H26 L28 16 V21 H20 Z" fill="#14b8a6"/>
          <path d="M21 13.5 H25 L26 16 H21 Z" fill="#e0f2fe"/>
          <circle cx="7" cy="22.5" r="3.25" fill="#1e293b"/>
          <circle cx="7" cy="22.5" r="1.25" fill="#94a3b8"/>
          <circle cx="15" cy="22.5" r="3.25" fill="#1e293b"/>
          <circle cx="15" cy="22.5" r="1.25" fill="#94a3b8"/>
          <circle cx="24" cy="22.5" r="3.25" fill="#1e293b"/>
          <circle cx="24" cy="22.5" r="1.25" fill="#94a3b8"/>
        </svg>
      `;
    case "general":
    default:
      // Navy response van with emergency lights
      return `
        <svg viewBox="0 0 32 32" width="24" height="24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <rect x="13" y="6" width="6" height="2" rx="0.5" fill="#38bdf8"/>
          <path d="M4 9.5 H20 L25 14 L27 17 V22 H4 Z" fill="#1e3a8a"/>
          <path d="M6 12 H11 V16 H6 Z" fill="#93c5fd"/>
          <path d="M13 12 H19 V16 H13 Z" fill="#93c5fd"/>
          <path d="M20 14 H24 L25.5 16.5 H20 Z" fill="#bae6fd"/>
          <line x1="4" y1="18" x2="27" y2="18" stroke="#38bdf8" stroke-width="1.2"/>
          <circle cx="9" cy="23" r="3.5" fill="#0f172a"/>
          <circle cx="9" cy="23" r="1.5" fill="#cbd5e1"/>
          <circle cx="23" cy="23" r="3.5" fill="#0f172a"/>
          <circle cx="23" cy="23" r="1.5" fill="#cbd5e1"/>
        </svg>
      `;
  }
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (character) => {
    const entities: Record<string, string> = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return entities[character] || character;
  });
}

export default function RescueOperationsMapCanvas({
  teams,
  selectedTeamId,
  onSelectTeam,
  filteredTeamType,
}: RescueOperationsMapCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<LeafletMap | null>(null);
  const markersLayerRef = useRef<LayerGroup | null>(null);
  const hasFittedBoundsRef = useRef(false);

  // Initialize Leaflet map once
  useEffect(() => {
    let cancelled = false;
    let createdMap: LeafletMap | null = null;

    async function initMap() {
      const L = await import("leaflet");
      if (cancelled || !containerRef.current) return;

      const map = L.map(containerRef.current, {
        zoomControl: false,
        preferCanvas: true,
        zoomAnimation: true,
      }).setView([20.5937, 78.9629], 5);

      const geoapifyApiKey = process.env.NEXT_PUBLIC_GEOAPIFY_API_KEY?.trim();
      const tileUrl = geoapifyApiKey
        ? `https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}.png?apiKey=${encodeURIComponent(geoapifyApiKey)}`
        : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";

      L.tileLayer(tileUrl, {
        maxZoom: geoapifyApiKey ? 20 : 19,
        attribution: geoapifyApiKey
          ? 'Powered by <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a> | &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a>'
          : '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors',
      }).addTo(map);

      L.control.zoom({ position: "bottomright" }).addTo(map);

      const markersGroup = L.layerGroup().addTo(map);
      markersLayerRef.current = markersGroup;
      mapRef.current = map;
      createdMap = map;
    }

    void initMap();

    return () => {
      cancelled = true;
      createdMap?.remove();
      mapRef.current = null;
      markersLayerRef.current = null;
    };
  }, []);

  // Update team markers whenever teams, selection, or filter changes
  useEffect(() => {
    let isCancelled = false;

    async function updateMarkers() {
      const L = await import("leaflet");
      if (isCancelled || !mapRef.current || !markersLayerRef.current) return;

      const map = mapRef.current;
      const layer = markersLayerRef.current;
      layer.clearLayers();

      // Filter teams by type
      const activeTeamsWithCoords = teams.filter((team) => {
        if (!team.is_active) return false;
        if (filteredTeamType !== "all" && team.team_type !== filteredTeamType) return false;
        return isValidCoordinate(team.latitude, team.longitude);
      });

      const bounds: [number, number][] = [];

      activeTeamsWithCoords.forEach((team) => {
        const lat = team.latitude as number;
        const lon = team.longitude as number;
        bounds.push([lat, lon]);

        const isSelected = selectedTeamId === team.id;
        const vehicleSvg = getVehicleSvg(team.team_type);
        const readableType = readableTeamType(team.team_type);
        const readableStatusText = readableStatus(team.status);

        // Custom HTML for the vehicle marker
        const markerHtml = `
          <div class="rq-ops-marker-wrapper ${isSelected ? "rq-ops-marker-selected" : ""}"
               tabindex="0"
               role="button"
               aria-label="${escapeHtml(team.name)} - ${readableType} (${readableStatusText})">
            <div class="rq-ops-marker-pin rq-ops-status-${team.status}">
              <div class="rq-ops-marker-icon-container">
                ${vehicleSvg}
              </div>
              <span class="rq-ops-marker-badge rq-ops-badge-${team.status}" aria-hidden="true"></span>
            </div>
            <div class="rq-ops-marker-label" title="${escapeHtml(team.name)}">
              ${escapeHtml(team.name)}
            </div>
          </div>
        `;

        const icon = L.divIcon({
          html: markerHtml,
          className: "rq-ops-custom-icon",
          iconSize: [48, 54],
          iconAnchor: [24, 50],
          popupAnchor: [0, -48],
        });

        const marker = L.marker([lat, lon], {
          icon,
          title: team.name,
          keyboard: true,
        });

        const popupContent = `
          <div class="rq-ops-popup">
            <div class="rq-ops-popup-header">
              <span class="rq-ops-popup-badge rq-ops-badge-${team.status}">${readableStatusText}</span>
              <strong class="rq-ops-popup-title">${escapeHtml(team.name)}</strong>
              <small class="rq-ops-popup-type">${readableType}</small>
            </div>
            <div class="rq-ops-popup-body">
              <div><span>Saved team location:</span> <strong>${lat.toFixed(5)}, ${lon.toFixed(5)}</strong></div>
              ${team.contact_phone ? `<div><span>Contact:</span> <strong>${escapeHtml(team.contact_phone)}</strong></div>` : ""}
            </div>
            <p class="rq-ops-popup-hint">Selected in detail panel below</p>
          </div>
        `;

        marker.bindPopup(popupContent, {
          closeButton: true,
          offset: [0, -10],
          className: "rq-ops-leaflet-popup",
        });

        marker.on("click", () => {
          onSelectTeam(team);
        });

        marker.on("keydown", (e: any) => {
          if (e.originalEvent?.key === "Enter" || e.originalEvent?.key === " ") {
            onSelectTeam(team);
            marker.openPopup();
          }
        });

        layer.addLayer(marker);

        if (isSelected) {
          marker.openPopup();
        }
      });

      // Fit bounds to markers on initial load or reset
      if (bounds.length > 0 && !hasFittedBoundsRef.current) {
        if (bounds.length === 1) {
          map.setView(bounds[0], 12);
        } else {
          map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
        }
        hasFittedBoundsRef.current = true;
      }
    }

    void updateMarkers();

    return () => {
      isCancelled = true;
    };
  }, [teams, selectedTeamId, filteredTeamType, onSelectTeam]);

  // Center on selected team if coordinate is valid
  useEffect(() => {
    if (!selectedTeamId || !mapRef.current) return;
    const selectedTeam = teams.find((t) => t.id === selectedTeamId);
    if (
      selectedTeam &&
      selectedTeam.latitude !== null &&
      selectedTeam.longitude !== null &&
      isValidCoordinate(selectedTeam.latitude, selectedTeam.longitude)
    ) {
      mapRef.current.flyTo([selectedTeam.latitude, selectedTeam.longitude], 13, {
        duration: 0.8,
      });
    }
  }, [selectedTeamId, teams]);

  return (
    <div className="rq-ops-map-canvas-container" aria-label="Rescue Operations Map Canvas">
      <div ref={containerRef} className="rq-ops-map-canvas" style={{ width: "100%", height: "100%" }} />
    </div>
  );
}
