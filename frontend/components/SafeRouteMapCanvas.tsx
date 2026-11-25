"use client";

import { useEffect, useRef, useState } from "react";
import type { Map as LeafletMap, LayerGroup } from "leaflet";
import type { MapDisasterEvent, MapHazardReport, MapSafeLocation } from "@/lib/api";
import type { RouteCandidate } from "@/lib/safe-route";

interface Props {
  origin: [number, number] | null;
  disasters: MapDisasterEvent[];
  verifiedHazards: MapHazardReport[];
  safeLocations: MapSafeLocation[];
  route: RouteCandidate | null;
  heading: number | null;
}

interface GeoapifyPlaceFeature {
  type?: string;
  id?: string;
  geometry?: {
    type?: string;
    coordinates?: [number, number];
  };
  properties?: {
    place_id?: string;
    name?: string;
    categories?: string[];
    address_line1?: string;
    address_line2?: string;
    formatted?: string;
  };
}

interface GeoapifyPlacesResponse {
  features?: GeoapifyPlaceFeature[];
}

function popupElement(title: string, subtitle: string): HTMLElement {
  const wrapper = document.createElement("div");
  const heading = document.createElement("strong");
  heading.textContent = title;
  const detail = document.createElement("div");
  detail.textContent = subtitle;
  detail.style.marginTop = "4px";
  wrapper.append(heading, detail);
  return wrapper;
}

function placeEmoji(categories: string[] = []): string {
  const category = categories.join(" ").toLowerCase();
  if (category.includes("healthcare") || category.includes("pharmacy")) return "✚";
  if (category.includes("education")) return "▤";
  if (category.includes("public_transport")) return "↗";
  if (category.includes("catering")) return "☕";
  if (category.includes("tourism") || category.includes("entertainment")) return "◆";
  if (category.includes("commercial") || category.includes("shop")) return "▣";
  if (category.includes("leisure") || category.includes("sport")) return "●";
  return "•";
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
    return entities[character];
  });
}

export default function SafeRouteMapCanvas({
  origin,
  disasters,
  verifiedHazards,
  safeLocations,
  route,
  heading,
}: Props) {
  const elementRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<LeafletMap | null>(null);
  const layersRef = useRef<LayerGroup | null>(null);
  const gpsLayerRef = useRef<LayerGroup | null>(null);
  const poiLayerRef = useRef<LayerGroup | null>(null);
  const lastFitRouteRef = useRef<string>("");
  const hasInitialViewportRef = useRef(false);
  const hasInitialGpsFixRef = useRef(false);
  const hasUserDraggedMapRef = useRef(false);
  const [mapReady, setMapReady] = useState(false);

  // Create the Leaflet map once. GPS updates and overlay updates never recreate it.
  useEffect(() => {
    let cancelled = false;
    let createdMap: LeafletMap | null = null;

    async function initialiseMap() {
      const L = await import("leaflet");
      if (cancelled || !elementRef.current) return;

      const map = L.map(elementRef.current, {
        zoomControl: false,
        preferCanvas: true,
        zoomAnimation: true,
        fadeAnimation: false,
        markerZoomAnimation: true,
      }).setView([20, 0], 2);

      // Keep the existing Geoapify base map style unchanged.
      const geoapifyApiKey = process.env.NEXT_PUBLIC_GEOAPIFY_API_KEY?.trim();
      const tileUrl = geoapifyApiKey
        ? `https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}.png?apiKey=${encodeURIComponent(geoapifyApiKey)}`
        : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";

      if (!geoapifyApiKey) {
        console.warn("[ResQNet map] NEXT_PUBLIC_GEOAPIFY_API_KEY is missing; using OpenStreetMap tiles as a fallback.");
      }

      L.tileLayer(tileUrl, {
        maxZoom: geoapifyApiKey ? 20 : 19,
        updateWhenZooming: false,
        updateWhenIdle: true,
        keepBuffer: 3,
        updateInterval: 150,
        attribution: geoapifyApiKey
          ? 'Powered by <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a> | &copy; <a href="https://openmaptiles.org/" target="_blank" rel="noreferrer">OpenMapTiles</a> | &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'
          : '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors',
      }).addTo(map);

      map.attributionControl.addAttribution("Routing by OSRM");
      L.control.zoom({ position: "bottomright" }).addTo(map);

      map.on("dragstart", () => {
        hasUserDraggedMapRef.current = true;
      });

      mapRef.current = map;
      layersRef.current = L.layerGroup().addTo(map);
      gpsLayerRef.current = L.layerGroup().addTo(map);
      poiLayerRef.current = L.layerGroup().addTo(map);
      createdMap = map;
      setMapReady(true);
    }

    void initialiseMap();

    return () => {
      cancelled = true;
      createdMap?.remove();
      mapRef.current = null;
      layersRef.current = null;
      gpsLayerRef.current = null;
      poiLayerRef.current = null;
    };
  }, []);

  // Fetch named points of interest for the visible map area. This layer is
  // independent from ResQNet's route, GPS, hazard and safe-location layers.
  useEffect(() => {
    if (!mapReady || !mapRef.current || !poiLayerRef.current) return;

    const apiKey = process.env.NEXT_PUBLIC_GEOAPIFY_API_KEY?.trim();
    const map = mapRef.current;
    const poiLayer = poiLayerRef.current;
    const cache = new Map<string, GeoapifyPlaceFeature[]>();
    let debounceTimer: ReturnType<typeof setTimeout> | null = null;
    let activeController: AbortController | null = null;
    let disposed = false;

    async function loadVisiblePlaces() {
      if (disposed || !mapRef.current || !poiLayerRef.current) return;

      const zoom = map.getZoom();
      if (!apiKey || zoom < 14) {
        poiLayer.clearLayers();
        return;
      }

      const bounds = map.getBounds();
      const west = bounds.getWest();
      const south = bounds.getSouth();
      const east = bounds.getEast();
      const north = bounds.getNorth();

      // Round bounds to avoid duplicate requests caused by tiny map movements.
      const cacheKey = [
        zoom,
        west.toFixed(3),
        south.toFixed(3),
        east.toFixed(3),
        north.toFixed(3),
      ].join(":");

      // A newer settled viewport always supersedes any request still in flight.
      activeController?.abort();
      activeController = null;
      let features = cache.get(cacheKey);
      if (!features) {
        const controller = new AbortController();
        activeController = controller;

        const params = new URLSearchParams({
          categories: [
            "commercial",
            "catering",
            "healthcare",
            "education",
            "public_transport",
            "tourism",
            "leisure",
          ].join(","),
          filter: `rect:${west},${north},${east},${south}`,
          limit: "60",
          lang: "en",
          apiKey,
        });

        try {
          const response = await fetch(`https://api.geoapify.com/v2/places?${params.toString()}`, {
            signal: controller.signal,
            headers: { Accept: "application/json" },
          });

          if (!response.ok) {
            throw new Error(`Geoapify Places API returned HTTP ${response.status}`);
          }

          const data = (await response.json()) as GeoapifyPlacesResponse;
          if (disposed || controller.signal.aborted) return;

          features = Array.isArray(data.features) ? data.features : [];
          cache.set(cacheKey, features);

          // Keep the in-memory cache bounded during long map sessions.
          if (cache.size > 24) {
            const oldestKey = cache.keys().next().value;
            if (oldestKey) cache.delete(oldestKey);
          }
        } catch (error) {
          if (error instanceof Error && error.name === "AbortError") return;
          console.warn("[ResQNet map] Could not load nearby places.", error);
          return;
        }
      }

      if (disposed || !features || !poiLayerRef.current) return;

      const L = await import("leaflet");
      if (disposed || !poiLayerRef.current) return;

      poiLayer.clearLayers();
      const seen = new Set<string>();

      features.forEach((feature) => {
        const coordinates = feature.geometry?.coordinates;
        const properties = feature.properties;
        const name = properties?.name?.trim();

        // Only draw named point features; avoid anonymous and malformed results.
        if (
          feature.geometry?.type !== "Point" ||
          !coordinates ||
          !Number.isFinite(coordinates[0]) ||
          !Number.isFinite(coordinates[1]) ||
          !name
        ) {
          return;
        }

        const [longitude, latitude] = coordinates;
        const placeKey =
          properties?.place_id ||
          feature.id ||
          `${name.toLowerCase()}:${latitude.toFixed(5)}:${longitude.toFixed(5)}`;

        if (seen.has(placeKey)) return;
        seen.add(placeKey);

        const categories = properties?.categories ?? [];
        const subtitle =
          properties?.address_line2 ||
          properties?.formatted ||
          categories.slice(-2).join(" · ") ||
          "Nearby place";

        const marker = L.marker([latitude, longitude], {
          keyboard: true,
          title: name,
          icon: L.divIcon({
            className: "rq-map-poi-icon",
            html: `<span style="display:flex;align-items:center;gap:5px;max-width:160px;padding:4px 8px;border:1px solid rgba(31,95,168,.22);border-radius:7px;background:rgba(255,255,255,.96);box-shadow:0 2px 8px rgba(16,36,58,.18);color:#17324d;font:600 11px/1.25 Arial,sans-serif;white-space:nowrap;"><span style="display:inline-flex;align-items:center;justify-content:center;flex:0 0 17px;width:17px;height:17px;border-radius:50%;background:#e8f1fb;color:#1f5fa8;font-size:11px;">${placeEmoji(categories)}</span><span style="overflow:hidden;text-overflow:ellipsis;">${escapeHtml(name)}</span></span>`,
            iconSize: [160, 28],
            iconAnchor: [80, 14],
          }),
        });

        marker
          .bindPopup(popupElement(name, subtitle))
          .addTo(poiLayer);
      });
    }

    function schedulePlaceFetch() {
      if (debounceTimer) clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        void loadVisiblePlaces();
      }, 500);
    }

    // Load once after the map is ready, then refresh after the user pans or zooms.
    schedulePlaceFetch();
    map.on("moveend", schedulePlaceFetch);
    map.on("zoomend", schedulePlaceFetch);

    return () => {
      disposed = true;
      map.off("moveend", schedulePlaceFetch);
      map.off("zoomend", schedulePlaceFetch);
      if (debounceTimer) clearTimeout(debounceTimer);
      activeController?.abort();
      cache.clear();
    };
  }, [mapReady]);

  // Draw safety data and the route independently of the frequently changing GPS fix.
  useEffect(() => {
    if (!mapReady || !mapRef.current || !layersRef.current) return;

    let cancelled = false;
    async function drawSafetyLayers() {
      const L = await import("leaflet");
      if (cancelled || !mapRef.current || !layersRef.current) return;

      const map = mapRef.current;
      const layers = layersRef.current;
      layers.clearLayers();
      const allBounds: [number, number][] = [];

      disasters.forEach((event) => {
        if (event.radius_km && event.radius_km > 0) {
          L.circle([event.latitude, event.longitude], {
            radius: event.radius_km * 1000,
            color: "#c62828",
            weight: 2,
            fillColor: "#ef4444",
            fillOpacity: 0.13,
            dashArray: "7 6",
          })
            .bindPopup(popupElement(event.name, `Mapped ${event.hazard_type} area · ${event.severity}`))
            .addTo(layers);
          allBounds.push([event.latitude, event.longitude]);
        } else {
          L.circleMarker([event.latitude, event.longitude], {
            radius: 8,
            color: "#c62828",
            fillColor: "#ef4444",
            fillOpacity: 0.9,
            weight: 2,
          })
            .bindPopup(popupElement(event.name, "Disaster record · boundary not mapped"))
            .addTo(layers);
          allBounds.push([event.latitude, event.longitude]);
        }
      });

      verifiedHazards.forEach((hazard) => {
        L.circle([hazard.latitude, hazard.longitude], {
          radius: 250,
          color: "#d97706",
          weight: 1.5,
          fillColor: "#f59e0b",
          fillOpacity: 0.16,
          dashArray: "3 5",
        })
          .bindPopup(popupElement(hazard.title, `Verified report · ${hazard.hazard_type}`))
          .addTo(layers);
        allBounds.push([hazard.latitude, hazard.longitude]);
      });

      safeLocations.forEach((location) => {
        const marker = L.marker([location.latitude, location.longitude], {
          icon: L.divIcon({
            className: "rq-map-safe-marker",
            html: '<span aria-hidden="true">+</span>',
            iconSize: [30, 30],
            iconAnchor: [15, 15],
          }),
        });
        const capacity =
          location.capacity > 0
            ? `${Math.max(0, location.capacity - location.current_occupancy)} spaces reported`
            : "Capacity not reported";
        marker
          .bindPopup(popupElement(location.name, `${location.type.replace(/_/g, " ")} · Open in ResQNet · ${capacity}`))
          .addTo(layers);
        allBounds.push([location.latitude, location.longitude]);
      });

      if (route) {
        L.polyline(route.coordinates, {
          color: "#0f766e",
          weight: 7,
          opacity: 0.95,
          lineCap: "round",
          lineJoin: "round",
          className: "rq-map-route-line",
        }).addTo(layers);

        // Direction chevrons remain positioned along the actual returned route geometry.
        const stride = Math.max(1, Math.floor(route.coordinates.length / 9));
        for (let index = stride; index < route.coordinates.length - 1; index += stride) {
          const a = route.coordinates[index - 1];
          const b = route.coordinates[index + 1];
          const angle = Math.atan2(
            (b[1] - a[1]) * Math.cos((b[0] * Math.PI) / 180),
            b[0] - a[0],
          ) * 180 / Math.PI;
          L.marker(route.coordinates[index], {
            interactive: false,
            icon: L.divIcon({
              className: "rq-route-direction",
              html: `<span style="transform:rotate(${angle}deg)">➤</span>`,
              iconSize: [20, 20],
              iconAnchor: [10, 10],
            }),
          }).addTo(layers);
        }
      }

      // Fit only when a genuinely new route arrives, or when the map receives its
      // first usable location/data. Later GPS fixes must not take control from the user.
      if (route && route.coordinates.length > 1) {
        const routeKey = `${route.coordinates.length}:${route.coordinates[0].join(",")}:${route.coordinates[route.coordinates.length - 1].join(",")}`;
        if (lastFitRouteRef.current !== routeKey) {
          map.fitBounds(L.latLngBounds(route.coordinates), { padding: [70, 70], maxZoom: 15 });
          lastFitRouteRef.current = routeKey;
          hasInitialViewportRef.current = true;
        }
      } else if (!hasInitialViewportRef.current && allBounds.length > 0) {
        map.fitBounds(L.latLngBounds(allBounds), { padding: [55, 55], maxZoom: 13 });
        hasInitialViewportRef.current = true;
      }

      map.invalidateSize();
    }

    void drawSafetyLayers();
    return () => {
      cancelled = true;
    };
  }, [mapReady, disasters, verifiedHazards, safeLocations, route]);

  // Center on the first GPS fix only. Subsequent fixes update the marker but
  // never move the viewport unless the user explicitly presses Recenter.
  useEffect(() => {
    if (!mapReady || !origin || hasInitialGpsFixRef.current || !mapRef.current) return;
    hasInitialGpsFixRef.current = true;
    if (!route && !hasUserDraggedMapRef.current) {
      mapRef.current.setView(origin, 13);
      hasInitialViewportRef.current = true;
    }
  }, [mapReady, origin, route]);

  // Update only the GPS layer when the device reports a new position or heading.
  // This avoids clearing/rebuilding hazards, safe locations and route geometry.
  useEffect(() => {
    if (!mapReady || !gpsLayerRef.current) return;

    let cancelled = false;
    async function updateGpsMarker() {
      const L = await import("leaflet");
      if (cancelled || !gpsLayerRef.current) return;

      const gpsLayer = gpsLayerRef.current;
      gpsLayer.clearLayers();
      if (!origin) return;

      const current = L.marker(origin, {
        icon: L.divIcon({
          className: "rq-map-current-marker",
          html: `<span class="rq-map-current-pulse"></span><span class="rq-map-current-core"></span>${
            heading !== null
              ? `<span class="rq-map-heading-arrow" style="transform:rotate(${heading}deg)">▲</span>`
              : ""
          }`,
          iconSize: [38, 38],
          iconAnchor: [19, 19],
        }),
        zIndexOffset: 1000,
      });
      current
        .bindPopup(popupElement("Your current location", "Detected by your device GPS"))
        .addTo(gpsLayer);
    }

    void updateGpsMarker();
    return () => {
      cancelled = true;
    };
  }, [mapReady, origin, heading]);

  return (
    <div className="rq-safe-map-canvas-wrap">
      <div
        ref={elementRef}
        className="rq-safe-map-canvas"
        aria-label="Interactive map showing your location, nearby places, mapped hazards and available safe locations"
      />
      <button
        className="rq-map-recenter"
        type="button"
        onClick={() => origin && mapRef.current?.setView(origin, 15, { animate: true, duration: 0.7 })}
        disabled={!origin}
      >
        <span aria-hidden="true">◎</span> Recenter
      </button>
      {!mapReady && <div className="rq-map-loading">Preparing map…</div>}
    </div>
  );
}
