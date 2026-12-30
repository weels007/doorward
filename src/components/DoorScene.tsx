/**
 * Thematic 3D doorway: a CSS-3D corridor of receding door frames with a
 * door that swings open, tactile floor dots, and a level threshold.
 * Pure CSS transforms (no WebGL, no bundle cost), decorative only
 * (aria-hidden; the heading carries the meaning), and fully still under
 * prefers-reduced-motion.
 */
export function DoorScene() {
  return (
    <div className="door-scene" aria-hidden="true">
      <div className="door-scene-stage">
        <div className="door-frame frame-far" />
        <div className="door-frame frame-mid" />
        <div className="door-frame frame-near">
          <div className="door-leaf">
            <span className="door-window" />
            <span className="door-handle" />
          </div>
          <div className="door-light" />
        </div>
        <div className="door-floor" />
        <div className="door-threshold" />
      </div>
      <p className="door-scene-caption">Level threshold. Wide doorway. Everyone gets in.</p>
    </div>
  );
}
