import { cloneElement, isValidElement, useEffect, useState, type ReactElement, type ReactNode } from "react";

export default function Typewriter({ children, onFinish, active = true }: {
  children: ReactNode;
  onFinish: () => void;
  active?: boolean;
}) {
  const [visible, setVisible] = useState(0);

  function reveal(limit: number) {
    let count = 0;
    function visit(node: ReactNode): ReactNode {
      if (typeof node === "string" || typeof node === "number") {
        const letters = Array.from(String(node));
        const shown = letters.slice(0, Math.max(0, limit - count)).join("");
        count += letters.length;
        return shown;
      }
      if (Array.isArray(node)) return node.map(visit);
      if (isValidElement<{ children?: ReactNode; "data-static"?: boolean }>(node) &&
          node.props.children != null && !node.props["data-static"]) {
        return cloneElement(node as ReactElement<{ children?: ReactNode }>, {}, visit(node.props.children));
      }
      return node;
    }
    return { content: visit(children), count };
  }

  const { content, count } = reveal(visible);

  useEffect(() => {
    if (!active) {
      setVisible(0);
      return;
    }
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !count) {
      onFinish();
      return;
    }
    const started = performance.now();
    const duration = Math.min(16000, Math.max(450, count * 12));
    let frame = 0;
    function draw(now: number) {
      const progress = Math.min(1, (now - started) / duration);
      if (progress === 1) onFinish();
      else {
        setVisible(Math.floor(progress * count));
        frame = requestAnimationFrame(draw);
      }
    }
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [active, count, onFinish]);

  return (
    <>
      {active && <button className="skip-typing" type="button" onClick={onFinish}>Show full answer</button>}
      {active ? content : children}
      {active && <span className="typing-cursor" aria-hidden="true" />}
    </>
  );
}
