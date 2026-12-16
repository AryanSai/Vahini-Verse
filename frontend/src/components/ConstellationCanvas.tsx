"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import type {
  ConstellationResponse,
  UniverseResponse,
} from "@/lib/types";

const ForceGraph3D = dynamic(() => import("react-force-graph-3d"), {
  ssr: false,
});

export type NodeKind = "vahini" | "hub_concept" | "section" | "concept";

export interface HoveredNodeInfo {
  id: string;
  label: string;
  kind: NodeKind;
  sublabel?: string;
  extra?: string;
  color?: string;
}

export type LabelMode = "major" | "all" | "off";

interface CanvasNode extends HoveredNodeInfo {
  size: number;
  color: string;
  fx?: number;
  fy?: number;
  fz?: number;
  x?: number;
  y?: number;
  z?: number;
}

interface CanvasLink {
  source: string;
  target: string;
  weight: number;
  relation: string;
  isAsterism?: boolean;
}

const STYLE_COLORS: Record<string, string> = {
  narrative_epic: "#38bdf8",
  discourse: "#c084fc",
  scriptural_commentary: "#34d399",
  qa_dialogue: "#fb7185",
};

function getVahiniStyleColor(style: string): string {
  return STYLE_COLORS[style] ?? "#38bdf8";
}

interface ConstellationCanvasProps {
  mode: "universe" | "constellation";
  universe: UniverseResponse | null;
  constellation: ConstellationResponse | null;
  highlightedVahinis: string[];
  highlightedConceptIds?: string[];
  selectedConceptId: string | null;
  visibleKinds: Record<NodeKind, boolean>;
  autoOrbit: boolean;
  showLines: boolean;
  labelMode: LabelMode;
  resetTrigger: number;
  zoomTrigger: { dir: 1 | -1; seq: number } | null;
  onSelectVahini: (vahiniId: string) => void;
  onSelectConcept: (conceptId: string) => void;
  onHoverNode: (node: HoveredNodeInfo | null) => void;
  onFocusChange?: (info: { id: string; label: string; connectionCount: number } | null) => void;
  clearFocusTrigger?: number;
}

const HUB_COLORS = ["#38bdf8", "#fb7185", "#34d399", "#f59e0b", "#a78bfa"];

const starTextureCache = new Map<string, THREE.CanvasTexture>();

function getStarTexture(colorHex: string, isHub = false): THREE.CanvasTexture {
  const key = `${colorHex}-${isHub ? "hub" : "dot"}`;
  const cached = starTextureCache.get(key);
  if (cached) return cached;

  const size = 128;
  const half = size / 2;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;

  if (isHub) {
    const grad = ctx.createRadialGradient(half, half, 2, half, half, half);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.18, colorHex);
    grad.addColorStop(0.42, `${colorHex}55`);
    grad.addColorStop(0.75, `${colorHex}12`);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);

    ctx.strokeStyle = `${colorHex}99`;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(half, half, half * 0.44, 0, Math.PI * 2);
    ctx.stroke();
  } else {
    const grad = ctx.createRadialGradient(half, half, 1, half, half, half);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.22, colorHex);
    grad.addColorStop(0.55, `${colorHex}28`);
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, size, size);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  starTextureCache.set(key, tex);
  return tex;
}

let ringTextureCache: THREE.CanvasTexture | null = null;
function getAstrolabeRingTexture(): THREE.CanvasTexture {
  if (ringTextureCache) return ringTextureCache;
  const size = 128;
  const half = size / 2;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;

  ctx.strokeStyle = "rgba(251, 191, 36, 0.9)";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(half, half, half - 10, 0, Math.PI * 2);
  ctx.stroke();

  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  ringTextureCache = tex;
  return tex;
}

function createTextSprite(
  text: string,
  color = "#e2e8f0",
  fontSize = 24,
  isPrimary = false
): THREE.Sprite {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const font = `${isPrimary ? "600" : "500"} ${fontSize}px "Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif`;
  ctx.font = font;
  const metrics = ctx.measureText(text);
  const padX = 16;
  const padY = 8;
  canvas.width = Math.ceil(metrics.width + padX * 2);
  canvas.height = fontSize + padY * 2;

  ctx.font = font;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.shadowColor = "rgba(0, 0, 0, 0.98)";
  ctx.shadowBlur = 10;
  ctx.fillStyle = color;
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);

  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthWrite: false,
    depthTest: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.renderOrder = 999;
  const scale = isPrimary ? 0.105 : 0.088;
  sprite.scale.set(canvas.width * scale, canvas.height * scale, 1);
  return sprite;
}

const edgeLabelCache = new Map<string, THREE.CanvasTexture>();
function createEdgeLabelSprite(text: string, color = "#fde68a"): THREE.Sprite {
  const key = `${text}-${color}`;
  let tex = edgeLabelCache.get(key);

  const fontSize = 18;
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const font = `500 ${fontSize}px "JetBrains Mono", ui-monospace, monospace`;
  ctx.font = font;
  const metrics = ctx.measureText(text);
  const padX = 14;
  const padY = 7;
  canvas.width = Math.ceil(metrics.width + padX * 2);
  canvas.height = fontSize + padY * 2;

  if (!tex) {
    const r = canvas.height / 2;
    ctx.fillStyle = "rgba(7, 8, 11, 0.88)";
    ctx.beginPath();
    ctx.roundRect(1, 1, canvas.width - 2, canvas.height - 2, r);
    ctx.fill();
    ctx.strokeStyle = "rgba(251, 191, 36, 0.35)";
    ctx.lineWidth = 1.4;
    ctx.stroke();

    ctx.font = font;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = color;
    ctx.fillText(text, canvas.width / 2, canvas.height / 2);

    tex = new THREE.CanvasTexture(canvas);
    tex.needsUpdate = true;
    edgeLabelCache.set(key, tex);
  }

  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthWrite: false,
    depthTest: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.renderOrder = 998;
  const scale = 0.085;
  sprite.scale.set(canvas.width * scale, canvas.height * scale, 1);
  return sprite;
}

/** Delicate outward star-spray fan behind each Vahini hub */
function createOutwardStarFan(
  seedStr: string,
  outwardAngle: number,
  spreadRadius: number
): THREE.Group {
  const group = new THREE.Group();
  let seed = 0;
  for (let i = 0; i < seedStr.length; i++) {
    seed = (seed * 31 + seedStr.charCodeAt(i)) % 9973;
  }
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };

  const count = 14;
  const pts: THREE.Vector3[] = [];
  const linePts: THREE.Vector3[] = [];
  const origin = new THREE.Vector3(0, 0, 0);

  for (let i = 0; i < count; i++) {
    const fanAngle = outwardAngle + (rand() - 0.5) * 0.72;
    const dist = spreadRadius * (0.45 + rand() * 1.15);
    const y = (rand() - 0.5) * spreadRadius * 0.65;
    const p = new THREE.Vector3(Math.cos(fanAngle) * dist, y, Math.sin(fanAngle) * dist);
    pts.push(p);
    linePts.push(origin, p);
  }

  const lineGeom = new THREE.BufferGeometry().setFromPoints(linePts);
  const lineMat = new THREE.LineBasicMaterial({
    color: "#cbd5e1",
    transparent: true,
    opacity: 0.16,
    depthWrite: false,
  });
  group.add(new THREE.LineSegments(lineGeom, lineMat));

  const starGeom = new THREE.BufferGeometry().setFromPoints(pts);
  const starMat = new THREE.PointsMaterial({
    color: "#e2e8f0",
    size: 2.1,
    transparent: true,
    opacity: 0.78,
    depthWrite: false,
  });
  group.add(new THREE.Points(starGeom, starMat));

  return group;
}

function createOrbitalRing(radius: number, color: string, opacity: number): THREE.LineLoop {
  const segments = 160;
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i < segments; i++) {
    const theta = (i / segments) * Math.PI * 2;
    pts.push(new THREE.Vector3(Math.cos(theta) * radius, 0, Math.sin(theta) * radius));
  }
  const geom = new THREE.BufferGeometry().setFromPoints(pts);
  const mat = new THREE.LineBasicMaterial({
    color,
    transparent: true,
    opacity,
    depthWrite: false,
  });
  return new THREE.LineLoop(geom, mat);
}

export default function ConstellationCanvas({
  mode,
  universe,
  constellation,
  highlightedVahinis,
  highlightedConceptIds,
  selectedConceptId,
  visibleKinds,
  autoOrbit,
  showLines,
  labelMode,
  resetTrigger,
  zoomTrigger,
  onSelectVahini,
  onSelectConcept,
  onHoverNode,
  onFocusChange,
  clearFocusTrigger,
}: ConstellationCanvasProps) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const fgRef = useRef<any>(null);
  const backdropGroupRef = useRef<THREE.Group | null>(null);
  const [dimensions, setDimensions] = useState({ width: 1200, height: 800 });
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);
  const [clickedNodeId, setClickedNodeId] = useState<string | null>(null);

  // Clear clicked node when switching mode or closing concept drawer
  useEffect(() => {
    setClickedNodeId(null);
    setHoveredNodeId(null);
    onFocusChange?.(null);
  }, [mode, constellation?.vahini.id, clearFocusTrigger, onFocusChange]);

  useEffect(() => {
    if (selectedConceptId) {
      setClickedNodeId(selectedConceptId);
    }
  }, [selectedConceptId]);

  useEffect(() => {
    const update = () => {
      setDimensions({ width: window.innerWidth, height: window.innerHeight });
    };
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  // Build quiet, crisp deep-space backdrop + subtle celestial ring
  useEffect(() => {
    const fg = fgRef.current;
    if (!fg) return;
    const scene = fg.scene?.() as THREE.Scene | undefined;
    if (!scene) return;

    if (backdropGroupRef.current) {
      scene.remove(backdropGroupRef.current);
      backdropGroupRef.current = null;
    }

    const group = new THREE.Group();
    group.name = "vahiniverse-obsidian-sky";

    const starCount = 2200;
    const pos = new Float32Array(starCount * 3);
    const col = new Float32Array(starCount * 3);
    const palette = [
      new THREE.Color("#f4efe6"),
      new THREE.Color("#fde68a"),
      new THREE.Color("#bae6fd"),
      new THREE.Color("#a5b4fc"),
    ];
    for (let i = 0; i < starCount; i++) {
      const r = 680 + Math.random() * 1550;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
      pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
      pos[i * 3 + 2] = r * Math.cos(phi);

      const c = palette[i % palette.length];
      col[i * 3] = c.r;
      col[i * 3 + 1] = c.g;
      col[i * 3 + 2] = c.b;
    }
    const starGeom = new THREE.BufferGeometry();
    starGeom.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    starGeom.setAttribute("color", new THREE.BufferAttribute(col, 3));
    group.add(
      new THREE.Points(
        starGeom,
        new THREE.PointsMaterial({
          size: 1.85,
          vertexColors: true,
          transparent: true,
          opacity: 0.68,
          depthWrite: false,
        })
      )
    );

    if (mode === "universe") {
      group.add(createOrbitalRing(225, "#fbbf24", 0.14));
      group.add(createOrbitalRing(315, "#38bdf8", 0.06));
    } else {
      group.add(createOrbitalRing(102, "#38bdf8", 0.14));
      group.add(createOrbitalRing(198, "#fbbf24", 0.1));
    }

    scene.add(group);
    backdropGroupRef.current = group;

    let rafId = 0;
    const animateSky = () => {
      if (backdropGroupRef.current) {
        backdropGroupRef.current.rotation.y += 0.00012;
        backdropGroupRef.current.rotation.x += 0.00002;
      }
      rafId = requestAnimationFrame(animateSky);
    };
    rafId = requestAnimationFrame(animateSky);
    return () => cancelAnimationFrame(rafId);
  }, [mode, universe, constellation]);

  // Configure OrbitControls auto-rotate
  useEffect(() => {
    const fg = fgRef.current;
    if (!fg) return;
    const controls = fg.controls?.();
    if (controls) {
      controls.autoRotate = autoOrbit && !clickedNodeId;
      controls.autoRotateSpeed = mode === "universe" ? 0.28 : 0.2;
      controls.enableDamping = true;
      controls.dampingFactor = 0.08;
    }
  }, [autoOrbit, clickedNodeId, mode, universe, constellation]);

  // Smooth camera framing on mode switch or reset
  useEffect(() => {
    const fg = fgRef.current;
    if (!fg) return;
    const dist = mode === "universe" ? 490 : 340;
    fg.cameraPosition({ x: 0, y: 175, z: dist }, { x: 0, y: 0, z: 0 }, 900);
  }, [mode, constellation?.vahini.id, resetTrigger]);

  // Handle imperative zoom in / zoom out from camera stack
  useEffect(() => {
    if (!zoomTrigger || !fgRef.current) return;
    const camera = fgRef.current.camera?.();
    if (!camera) return;
    const factor = zoomTrigger.dir > 0 ? 0.78 : 1.28;
    fgRef.current.cameraPosition(
      {
        x: camera.position.x * factor,
        y: camera.position.y * factor,
        z: camera.position.z * factor,
      },
      { x: 0, y: 0, z: 0 },
      380
    );
  }, [zoomTrigger]);

  const rawGraph = useMemo<{ nodes: CanvasNode[]; links: CanvasLink[] }>(() => {
    if (mode === "universe" && universe) {
      const sortedVahinis = [...universe.vahinis].sort((a, b) =>
        a.style.localeCompare(b.style) || a.name.localeCompare(b.name)
      );
      const totalV = sortedVahinis.length || 15;
      const vahiniNodes: CanvasNode[] = sortedVahinis.map((v, idx) => {
        const angle = (idx / totalV) * Math.PI * 2;
        const radius = 225;
        const height = Math.sin(angle * 2) * 18;
        return {
          id: v.id,
          label: v.name,
          sublabel: `${v.chunk_count} passages · ${v.section_count} sections`,
          extra: v.theme,
          kind: "vahini" as const,
          size: Math.max(9.5, Math.min(16, 7.5 + Math.sqrt(v.chunk_count) * 0.36)),
          color: getVahiniStyleColor(v.style),
          fx: Math.cos(angle) * radius,
          fy: height,
          fz: Math.sin(angle) * radius,
        };
      });

      const totalH = universe.hub_concepts.length || 1;
      const hubNodes: CanvasNode[] = universe.hub_concepts.map((c, idx) => {
        const phi = Math.acos(1 - (2 * (idx + 0.5)) / totalH);
        const theta = Math.PI * (1 + Math.sqrt(5)) * idx;
        const r = 42 + (idx % 4) * 26;
        return {
          id: c.id,
          label: c.name,
          sublabel: `Shared across ${c.vahini_count} Vahinis · ${c.chunk_count} mentions`,
          extra: c.sanskrit_terms?.join(", "),
          kind: "hub_concept" as const,
          size: Math.max(4.5, Math.min(9.5, 3.2 + c.vahini_count * 0.34)),
          color: c.vahini_count >= 12 ? "#fbbf24" : "#f59e0b",
          fx: r * Math.sin(phi) * Math.cos(theta),
          fy: r * Math.cos(phi) * 0.75,
          fz: r * Math.sin(phi) * Math.sin(theta),
        };
      });

      const links: CanvasLink[] = universe.links.map((l) => ({
        source: l.source,
        target: l.target,
        weight: l.weight,
        relation: l.weight > 1 ? `mentions (${l.weight})` : "mentions",
      }));
      return { nodes: [...vahiniNodes, ...hubNodes], links };
    }

    if (mode === "constellation" && constellation) {
      const sectionNodes: CanvasNode[] = constellation.sections.map((s, idx) => {
        const angle = (idx / Math.max(1, constellation.sections.length)) * Math.PI * 2;
        const r = 102;
        return {
          id: s.id,
          label: s.title,
          sublabel: `${s.chunk_count} passages`,
          kind: "section" as const,
          size: Math.max(4.5, Math.min(7.5, 3.5 + Math.sqrt(s.chunk_count) * 0.4)),
          color: "#38bdf8",
          fx: Math.cos(angle) * r,
          fy: Math.sin(angle * 3) * 18,
          fz: Math.sin(angle) * r,
        };
      });

      const conceptNodes: CanvasNode[] = constellation.concepts.map((c, idx) => {
        const angle =
          (idx / Math.max(1, constellation.concepts.length)) * Math.PI * 2 + 0.25;
        const r = 178 + (idx % 3) * 24;
        return {
          id: c.id,
          label: c.name,
          sublabel: `${c.chunk_count} mentions in this Vahini`,
          extra: c.sanskrit_terms?.join(", "),
          kind: "concept" as const,
          size: Math.max(4.5, Math.min(9.5, 3.5 + Math.sqrt(c.chunk_count) * 0.48)),
          color: HUB_COLORS[idx % HUB_COLORS.length],
          fx: Math.cos(angle) * r,
          fy: Math.cos(angle * 2) * 36,
          fz: Math.sin(angle) * r,
        };
      });

      const nodes: CanvasNode[] = [
        {
          id: constellation.vahini.id,
          label: constellation.vahini.name,
          sublabel: constellation.vahini.theme,
          kind: "vahini",
          size: 15,
          color: "#f59e0b",
          fx: 0,
          fy: 0,
          fz: 0,
        },
        ...sectionNodes,
        ...conceptNodes,
      ];

      const asterismLinks: CanvasLink[] = [];
      if (sectionNodes.length > 2) {
        for (let i = 0; i < sectionNodes.length; i++) {
          const next = sectionNodes[(i + 1) % sectionNodes.length];
          asterismLinks.push({
            source: sectionNodes[i].id,
            target: next.id,
            weight: 1.5,
            relation: "sequence",
            isAsterism: true,
          });
        }
      }

      const links: CanvasLink[] = [
        ...constellation.sections.map((s) => ({
          source: constellation.vahini.id,
          target: s.id,
          weight: 2,
          relation: "contains",
          isAsterism: true,
        })),
        ...asterismLinks,
        ...constellation.links.map((l) => ({
          source: l.source,
          target: l.target,
          weight: l.weight,
          relation: l.weight > 1 ? `mentions (${l.weight})` : "mentions",
        })),
      ];
      return { nodes, links };
    }

    return { nodes: [], links: [] };
  }, [mode, universe, constellation]);

  // Filter nodes & links by Legend visibility toggles
  const graphData = useMemo(() => {
    const visibleNodes = rawGraph.nodes.filter((n) => visibleKinds[n.kind]);
    const visibleIdSet = new Set(visibleNodes.map((n) => n.id));
    const visibleLinks = showLines
      ? rawGraph.links.filter(
          (l) => visibleIdSet.has(l.source) && visibleIdSet.has(l.target)
        )
      : [];
    return { nodes: visibleNodes, links: visibleLinks };
  }, [rawGraph, visibleKinds, showLines]);

  // Continuous 3D orbital & vertical motion for all constellations and stars
  useEffect(() => {
    if (!autoOrbit || clickedNodeId) return;
    let rafId = 0;
    const start = performance.now();

    const animateNodes = (now: number) => {
      const t = (now - start) * 0.001;
      for (const n of graphData.nodes) {
        if (n.kind === "vahini" && mode === "constellation") continue;
        const anyN = n as CanvasNode & {
          _bx?: number;
          _by?: number;
          _bz?: number;
          _phase?: number;
        };
        if (anyN._bx === undefined) {
          anyN._bx = anyN.fx ?? anyN.x ?? 0;
          anyN._by = anyN.fy ?? anyN.y ?? 0;
          anyN._bz = anyN.fz ?? anyN.z ?? 0;
          anyN._phase = Math.atan2(anyN._bz, anyN._bx);
        }
        const bx = anyN._bx;
        const by = anyN._by ?? 0;
        const bz = anyN._bz ?? 0;
        const phase = anyN._phase ?? 0;

        // Gentle meditative orbital speeds & directions per tier
        const speed =
          n.kind === "vahini"
            ? 0.025
            : n.kind === "hub_concept"
              ? -0.035
              : n.kind === "section"
                ? 0.03
                : -0.02;
        const angle = t * speed;
        const cosA = Math.cos(angle);
        const sinA = Math.sin(angle);

        const nx = bx * cosA - bz * sinA;
        const nz = bx * sinA + bz * cosA;
        const bobAmp = n.kind === "vahini" ? 7 : 5;
        const ny = by + Math.sin(t * 0.35 + phase * 2) * bobAmp;

        anyN.fx = nx;
        anyN.fy = ny;
        anyN.fz = nz;
        anyN.x = nx;
        anyN.y = ny;
        anyN.z = nz;
      }
      rafId = requestAnimationFrame(animateNodes);
    };

    rafId = requestAnimationFrame(animateNodes);
    return () => cancelAnimationFrame(rafId);
  }, [autoOrbit, clickedNodeId, mode, graphData]);

  // Active focus node: hover takes priority, otherwise clicked node
  const focusNodeId = hoveredNodeId ?? clickedNodeId;

  // Compute direct neighborhood of focusNodeId
  const focusNeighborhood = useMemo(() => {
    if (!focusNodeId) return null;
    const neighbors = new Set<string>([focusNodeId]);
    for (const l of graphData.links) {
      if (l.source === focusNodeId) neighbors.add(l.target);
      if (l.target === focusNodeId) neighbors.add(l.source);
    }
    return neighbors;
  }, [focusNodeId, graphData.links]);

  const highlightSet = useMemo(() => new Set(highlightedVahinis), [highlightedVahinis]);
  const conceptHighlightSet = useMemo(
    () => new Set(highlightedConceptIds ?? []),
    [highlightedConceptIds]
  );

  const buildNodeObject = useCallback(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (node: any) => {
      const group = new THREE.Group();
      const isFocused = focusNodeId === node.id;
      const isNeighbor = focusNeighborhood ? focusNeighborhood.has(node.id) : false;
      const isPairHighlighted = conceptHighlightSet.has(node.id);
      const isHighlighted =
        isFocused ||
        isPairHighlighted ||
        (node.kind === "vahini" && highlightSet.has(node.id)) ||
        (selectedConceptId && node.id === selectedConceptId);

      const isDimmed =
        !isPairHighlighted &&
        ((focusNeighborhood !== null && !isNeighbor) ||
          (focusNeighborhood === null &&
            highlightSet.size > 0 &&
            node.kind === "vahini" &&
            !highlightSet.has(node.id)));

      const color = isHighlighted || isNeighbor ? "#fbbf24" : node.color;
      const r = node.size ?? 6;
      const isVahini = node.kind === "vahini";

      const starSprite = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: getStarTexture(color, isVahini || isFocused),
          transparent: true,
          opacity: isDimmed ? 0.14 : 0.98,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        })
      );
      const spriteScale = isVahini ? r * 3.1 : isNeighbor ? r * 2.6 : r * 2.2;
      starSprite.scale.set(spriteScale, spriteScale, 1);
      group.add(starSprite);

      if (isVahini || isFocused || isHighlighted) {
        const ringSprite = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: getAstrolabeRingTexture(),
            color: new THREE.Color(isHighlighted || isFocused ? "#fbbf24" : color),
            transparent: true,
            opacity: isDimmed ? 0.08 : isFocused || isHighlighted ? 0.92 : 0.45,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
          })
        );
        const ringScale = isVahini ? r * 4.4 : r * 3.6;
        ringSprite.scale.set(ringScale, ringScale, 1);
        group.add(ringSprite);
      }

      if (isVahini) {
        const orbitR = r * 1.65;
        for (let i = 0; i < 3; i++) {
          const ang = (i * Math.PI * 2) / 3 + 0.4;
          const sat = new THREE.Sprite(
            new THREE.SpriteMaterial({
              map: getStarTexture(color, false),
              transparent: true,
              opacity: isDimmed ? 0.1 : 0.85,
              blending: THREE.AdditiveBlending,
              depthWrite: false,
            })
          );
          const satScale = r * 0.72;
          sat.scale.set(satScale, satScale, 1);
          sat.position.set(
            Math.cos(ang) * orbitR,
            Math.sin(ang * 2) * (orbitR * 0.35),
            Math.sin(ang) * orbitR
          );
          group.add(sat);
        }
      }

      // Outward star-spray cluster behind each Vahini hub in Universe mode
      if (mode === "universe" && isVahini && !isDimmed) {
        const outwardAngle = Math.atan2(node.fz ?? 0, node.fx ?? 1);
        group.add(createOutwardStarFan(node.id, outwardAngle, 34));
      }

      // Show labels only on focused/hovered/pair-highlighted stars or per labelMode
      const shouldShowLabel =
        isFocused ||
        isPairHighlighted ||
        hoveredNodeId === node.id ||
        (labelMode !== "off" &&
          (labelMode === "all" ||
            isVahini ||
            isHighlighted ||
            (mode === "constellation" && node.kind === "concept" && r >= 6.5)));

      if (shouldShowLabel && !isDimmed) {
        const textSprite = createTextSprite(
          node.label,
          isVahini || isFocused ? "#f8fafc" : "#fde68a",
          isVahini || isFocused ? 25 : 21,
          isVahini || Boolean(isFocused) || isNeighbor
        );
        textSprite.position.set(0, isVahini ? r + 9 : -(r + 10), 0);
        group.add(textSprite);
      }

      return group;
    },
    [
      focusNodeId,
      hoveredNodeId,
      focusNeighborhood,
      highlightSet,
      conceptHighlightSet,
      selectedConceptId,
      mode,
      labelMode,
    ]
  );

  const buildLinkObject = useCallback(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (link: any) => {
      if (!focusNodeId) return new THREE.Group();
      const srcId = typeof link.source === "object" ? link.source.id : link.source;
      const tgtId = typeof link.target === "object" ? link.target.id : link.target;
      if (srcId !== focusNodeId && tgtId !== focusNodeId) {
        return new THREE.Group();
      }
      const label = link.relation || "connected";
      const color = link.isAsterism ? "#7dd3fc" : "#fde68a";
      return createEdgeLabelSprite(label, color);
    },
    [focusNodeId]
  );

  const handleNodeClick = useCallback(
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (node: any) => {
      if (fgRef.current && node.x !== undefined) {
        const dist = 195;
        const distRatio = 1 + dist / Math.hypot(node.x || 1, node.y || 1, node.z || 1);
        fgRef.current.cameraPosition(
          {
            x: (node.x || 0) * distRatio,
            y: (node.y || 0) * distRatio + 28,
            z: (node.z || 0) * distRatio,
          },
          node,
          750
        );
      }

      if (node.kind === "vahini" && mode === "universe") {
        onSelectVahini(node.id);
        return;
      }

      const next = clickedNodeId === node.id ? null : node.id;
      setClickedNodeId(next);
      if (next) {
        const count = graphData.links.filter(
          (l) => l.source === node.id || l.target === node.id
        ).length;
        onFocusChange?.({ id: node.id, label: node.label, connectionCount: count });
      } else {
        onFocusChange?.(null);
      }

      if (node.kind === "hub_concept" || node.kind === "concept") {
        onSelectConcept(node.id);
      }
    },
    [mode, clickedNodeId, onSelectVahini, onSelectConcept, graphData.links, onFocusChange]
  );

  return (
    <div className="absolute inset-0 overflow-hidden bg-[#060811]">
      {/* Homepage 4K observatory backdrop in rich, less-transparent mode */}
      <img
        src={
          mode === "universe"
            ? "/assets/layers/s1-scene-3840.webp"
            : "/assets/layers/s5-scene-3840.webp"
        }
        alt=""
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-55 transition-opacity duration-700"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_45%,rgba(6,8,17,0.28)_0%,rgba(6,8,17,0.58)_65%,rgba(4,6,13,0.82)_100%)]"
      />
      <ForceGraph3D
        ref={fgRef}
        width={dimensions.width}
        height={dimensions.height}
        graphData={graphData}
        backgroundColor="rgba(0,0,0,0)"
        cooldownTime={Infinity}
        showNavInfo={false}
        nodeThreeObject={buildNodeObject}
        linkColor={(link) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const l = link as any;
          const srcId = typeof l.source === "object" ? l.source.id : l.source;
          const tgtId = typeof l.target === "object" ? l.target.id : l.target;

          if (focusNodeId) {
            return srcId === focusNodeId || tgtId === focusNodeId
              ? "rgba(246, 196, 83, 0.9)"
              : "rgba(244, 239, 230, 0.04)";
          }
          if (highlightSet.size > 0 && highlightSet.has(srcId)) {
            return "rgba(246, 196, 83, 0.85)";
          }
          if (l.isAsterism) {
            return "rgba(92, 200, 255, 0.34)";
          }
          return "rgba(246, 196, 83, 0.22)";
        }}
        linkWidth={(link) => {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const l = link as any;
          const srcId = typeof l.source === "object" ? l.source.id : l.source;
          const tgtId = typeof l.target === "object" ? l.target.id : l.target;
          if (focusNodeId && (srcId === focusNodeId || tgtId === focusNodeId)) {
            return 1.5;
          }
          if (highlightSet.size > 0 && highlightSet.has(srcId)) return 1.4;
          return 0.38;
        }}
        linkCurvature={0}
        linkDirectionalParticles={(link) => {
          // Only animate a subtle pulse along the active 2-star relationship pair
          if (conceptHighlightSet.size < 2) return 0;
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const l = link as any;
          const srcId = typeof l.source === "object" ? l.source.id : l.source;
          const tgtId = typeof l.target === "object" ? l.target.id : l.target;
          return conceptHighlightSet.has(srcId) && conceptHighlightSet.has(tgtId) ? 2 : 0;
        }}
        linkDirectionalParticleWidth={2.2}
        linkDirectionalParticleSpeed={0.004}
        linkDirectionalParticleColor={() => "#fbbf24"}
        onBackgroundClick={() => {
          setClickedNodeId(null);
          onFocusChange?.(null);
        }}
        onNodeHover={(node) => {
          document.body.style.cursor = node ? "pointer" : "default";
          if (!node) {
            setHoveredNodeId(null);
            onHoverNode(null);
            return;
          }
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const n = node as any;
          setHoveredNodeId(n.id);
          onHoverNode({
            id: n.id,
            label: n.label,
            kind: n.kind,
            sublabel: n.sublabel,
            extra: n.extra,
            color: n.color,
          });
        }}
        onNodeClick={handleNodeClick}
      />
    </div>
  );
}
