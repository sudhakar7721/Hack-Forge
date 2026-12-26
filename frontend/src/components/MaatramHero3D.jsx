import React, { useEffect, useRef, useState } from 'react';
import { BarChart3, GraduationCap, Leaf, Network, Users } from 'lucide-react';

function supportsWebGL() {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')),
    );
  } catch {
    return false;
  }
}

export default function MaatramHero3D({ scene: sceneType = 'student', variant = 'emerald', className = '' }) {
  const mountRef = useRef(null);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced || !supportsWebGL() || !mountRef.current) {
      setFallback(true);
      return;
    }

    let cancelled = false;
    let animationId = 0;
    let cleanupFn = null;

    import('three')
      .then((THREE) => {
        if (cancelled || !mountRef.current) return;
        const container = mountRef.current;
        const width = Math.max(container.clientWidth || 260, 180);
        const height = Math.max(container.clientHeight || 220, 160);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 50);
        camera.position.set(0, 1.35, 5.2);
        camera.lookAt(0, 0.1, 0);

        const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(width, height);
        container.innerHTML = '';
        container.appendChild(renderer.domElement);

        scene.add(new THREE.AmbientLight(0xfff7cc, 1.1));
        const goldLight = new THREE.DirectionalLight(0xf4d21f, 1.85);
        goldLight.position.set(3.2, 4.5, 3.5);
        scene.add(goldLight);
        const emeraldLight = new THREE.PointLight(0x2eb89b, 2.1, 14);
        emeraldLight.position.set(-2.5, 1.5, 2.5);
        scene.add(emeraldLight);

        const root = new THREE.Group();
        scene.add(root);

        const goldMat = new THREE.MeshStandardMaterial({
          color: 0xf4d21f,
          emissive: 0x7a5e00,
          emissiveIntensity: 0.4,
          metalness: 0.72,
          roughness: 0.25,
        });
        const emeraldMat = new THREE.MeshStandardMaterial({
          color: 0x176357,
          emissive: 0x0b2d27,
          emissiveIntensity: 0.35,
          metalness: 0.32,
          roughness: 0.38,
        });
        const mintMat = new THREE.MeshStandardMaterial({
          color: 0x39b98f,
          emissive: 0x124f45,
          emissiveIntensity: 0.4,
          metalness: 0.3,
          roughness: 0.3,
        });

        // Base dimensional platform shared across Maatram scenes
        const baseRing = new THREE.Mesh(new THREE.TorusGeometry(1.42, 0.032, 16, 64), goldMat);
        baseRing.rotation.x = Math.PI / 2;
        baseRing.position.y = -0.88;
        root.add(baseRing);

        const innerDisc = new THREE.Mesh(
          new THREE.CylinderGeometry(1.26, 1.32, 0.07, 48),
          new THREE.MeshStandardMaterial({
            color: variant === 'charcoal' ? 0x1a2621 : 0x124f45,
            emissive: 0x0b2d27,
            emissiveIntensity: 0.45,
            metalness: 0.3,
            roughness: 0.48,
            transparent: true,
            opacity: 0.9,
          }),
        );
        innerDisc.position.y = -0.92;
        root.add(innerDisc);

        let updateScene = () => {};

        if (sceneType === 'alumni') {
          // Interconnected 3D Alumni & Mentorship Constellation
          const nodePositions = [
            [0, 0.25, 0],
            [-0.95, 0.55, 0.35],
            [0.95, 0.45, -0.35],
            [-0.65, -0.35, -0.65],
            [0.72, -0.3, 0.65],
            [0, 0.85, -0.25],
          ];
          const nodes = nodePositions.map((pos, i) => {
            const sphere = new THREE.Mesh(
              new THREE.SphereGeometry(i === 0 ? 0.22 : 0.13, 24, 24),
              i % 2 === 0 ? goldMat : mintMat,
            );
            sphere.position.set(...pos);
            root.add(sphere);
            return { mesh: sphere, baseY: pos[1], phase: i * 0.9 };
          });
          const linePoints = [];
          for (let i = 1; i < nodePositions.length; i++) {
            linePoints.push(new THREE.Vector3(...nodePositions[0]), new THREE.Vector3(...nodePositions[i]));
          }
          linePoints.push(
            new THREE.Vector3(...nodePositions[1]), new THREE.Vector3(...nodePositions[5]),
            new THREE.Vector3(...nodePositions[2]), new THREE.Vector3(...nodePositions[5]),
          );
          const lineGeo = new THREE.BufferGeometry().setFromPoints(linePoints);
          const lineMat = new THREE.LineBasicMaterial({ color: 0xf4d21f, transparent: true, opacity: 0.55 });
          root.add(new THREE.LineSegments(lineGeo, lineMat));

          updateScene = (t) => {
            nodes.forEach((n) => {
              n.mesh.position.y = n.baseY + Math.sin(t * 1.4 + n.phase) * 0.06;
            });
          };
        } else if (sceneType === 'admin') {
          // Dimensional Analytics Pillars
          const heights = [0.65, 1.05, 1.42, 0.9, 1.25];
          const bars = heights.map((h, i) => {
            const bar = new THREE.Mesh(
              new THREE.BoxGeometry(0.28, h, 0.28),
              i % 2 === 0 ? goldMat : mintMat,
            );
            bar.position.set((i - 2) * 0.42, -0.82 + h / 2, 0);
            root.add(bar);
            return { mesh: bar, baseH: h, phase: i * 0.6 };
          });
          updateScene = (t) => {
            bars.forEach((b) => {
              const s = 1 + Math.sin(t * 1.5 + b.phase) * 0.08;
              b.mesh.scale.y = s;
              b.mesh.position.y = -0.82 + (b.baseH * s) / 2;
            });
          };
        } else if (sceneType === 'core') {
          // Interlocking Collaboration Rings & Team Nodes
          const ringA = new THREE.Mesh(new THREE.TorusGeometry(0.78, 0.055, 18, 56), goldMat);
          const ringB = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.05, 18, 56), mintMat);
          ringA.position.y = 0.08;
          ringB.position.y = 0.08;
          ringB.rotation.x = Math.PI / 3;
          root.add(ringA, ringB);
          const centerCore = new THREE.Mesh(new THREE.OctahedronGeometry(0.24, 0), goldMat);
          centerCore.position.y = 0.08;
          root.add(centerCore);
          updateScene = (t) => {
            ringA.rotation.y = t * 0.45;
            ringB.rotation.z = -t * 0.55;
            centerCore.rotation.y = -t * 0.7;
          };
        } else {
          // Student Academic Growth: Stacked Books + Graduation Cap
          const booksGroup = new THREE.Group();
          booksGroup.position.set(0, -0.58, 0);
          [
            { w: 1.52, h: 0.2, d: 1.12, color: 0x176357, y: 0, ry: 0.14 },
            { w: 1.34, h: 0.18, d: 1.0, color: 0x1e633c, y: 0.2, ry: -0.1 },
          ].forEach((spec) => {
            const cover = new THREE.Mesh(
              new THREE.BoxGeometry(spec.w, spec.h, spec.d),
              new THREE.MeshStandardMaterial({ color: spec.color, roughness: 0.4, metalness: 0.15 }),
            );
            cover.position.y = spec.y;
            cover.rotation.y = spec.ry;
            const trim = new THREE.Mesh(
              new THREE.BoxGeometry(spec.w * 0.94, spec.h * 0.65, spec.d * 0.92),
              new THREE.MeshStandardMaterial({ color: 0xfaf8f2, roughness: 0.7 }),
            );
            trim.position.y = spec.y;
            trim.rotation.y = spec.ry;
            booksGroup.add(cover, trim);
          });
          root.add(booksGroup);

          const capGroup = new THREE.Group();
          capGroup.position.set(0, 0.35, 0);
          const crown = new THREE.Mesh(
            new THREE.CylinderGeometry(0.46, 0.56, 0.36, 24),
            new THREE.MeshStandardMaterial({ color: 0x15120a, roughness: 0.45, metalness: 0.2 }),
          );
          const board = new THREE.Mesh(
            new THREE.BoxGeometry(1.36, 0.08, 1.36),
            new THREE.MeshStandardMaterial({ color: 0x1c1912, roughness: 0.35, metalness: 0.25 }),
          );
          board.position.y = 0.2;
          board.rotation.y = Math.PI / 4;
          const button = new THREE.Mesh(new THREE.SphereGeometry(0.08, 16, 16), goldMat);
          button.position.y = 0.26;
          const tassel = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.42, 12), goldMat);
          tassel.position.set(0.55, 0.02, 0.22);
          tassel.rotation.z = -0.22;
          capGroup.add(crown, board, button, tassel);
          root.add(capGroup);

          updateScene = (t) => {
            capGroup.position.y = 0.36 + Math.sin(t * 1.5) * 0.08;
            capGroup.rotation.z = Math.sin(t * 1.1) * 0.045;
          };
        }

        const pointer = { x: 0, y: 0 };
        const onPointerMove = (e) => {
          const rect = container.getBoundingClientRect();
          if (!rect.width || !rect.height) return;
          pointer.x = ((e.clientX - rect.left) / rect.width - 0.5) * 0.55;
          pointer.y = ((e.clientY - rect.top) / rect.height - 0.5) * 0.32;
        };
        container.addEventListener('pointermove', onPointerMove);

        const onResize = () => {
          if (!mountRef.current) return;
          const w = Math.max(mountRef.current.clientWidth || 260, 180);
          const h = Math.max(mountRef.current.clientHeight || 220, 160);
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          renderer.setSize(w, h);
        };
        window.addEventListener('resize', onResize);

        let paused = document.hidden;
        const onVisibility = () => { paused = document.hidden; };
        document.addEventListener('visibilitychange', onVisibility);

        const clock = new THREE.Clock();
        const renderLoop = () => {
          animationId = requestAnimationFrame(renderLoop);
          if (paused) return;
          const t = clock.getElapsedTime();
          root.rotation.y += (pointer.x - root.rotation.y * 0.4) * 0.04 + 0.003;
          root.rotation.x += (-pointer.y - root.rotation.x) * 0.04;
          baseRing.rotation.z = t * 0.25;
          updateScene(t);
          renderer.render(scene, camera);
        };
        renderLoop();

        cleanupFn = () => {
          cancelAnimationFrame(animationId);
          container.removeEventListener('pointermove', onPointerMove);
          window.removeEventListener('resize', onResize);
          document.removeEventListener('visibilitychange', onVisibility);
          renderer.dispose();
          if (renderer.domElement.parentNode === container) {
            container.removeChild(renderer.domElement);
          }
        };
      })
      .catch(() => {
        if (!cancelled) setFallback(true);
      });

    return () => {
      cancelled = true;
      if (cleanupFn) cleanupFn();
    };
  }, [sceneType, variant]);

  if (fallback) {
    const FallbackIcon =
      sceneType === 'alumni' ? Network
      : sceneType === 'admin' ? BarChart3
      : sceneType === 'core' ? Users
      : GraduationCap;
    return (
      <div className={`m3d-hero-fallback ${className}`.trim()} aria-hidden="true">
        <div className="m3d-fallback-ring" />
        <div className="m3d-fallback-core">
          <FallbackIcon size={46} />
        </div>
        <span className="m3d-fallback-leaf is-a"><Leaf size={16} /></span>
      </div>
    );
  }

  return <div ref={mountRef} className={`m3d-hero-canvas ${className}`.trim()} aria-hidden="true" />;
}
