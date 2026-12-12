import { useMotionPreference } from "../lib/motion-context";
import { useLayoutEffect, useRef } from "react";
import { m } from "framer-motion";

const ease = [0.16, 1, 0.3, 1];

// Preserve the original HTML/layout: no extra wrappers around grids or cards.
export function Reveal({ as = "div", children, delay = 0, className = "", ...props }) {
  const { reduced: reduce } = useMotionPreference();
  const Element = m[as];
  return <Element
    {...props}
    className={className}
    initial={reduce ? false : { opacity: 0, y: 18 }}
    animate={reduce ? { opacity: 1, y: 0 } : undefined}
    whileInView={{ opacity: 1, y: 0 }}
    viewport={{ once: true, amount: 0.08 }}
    transition={{ duration: reduce ? 0 : 0.55, delay: reduce ? 0 : delay, ease }}
  >{children}</Element>;
}

// Animate navigation without remounting forms, replaying API requests or
// transforming the ancestor of fixed dialogs/sticky summaries.
export function RouteMotion({ route, children }) {
  const ref = useRef(null);
  const { reduced: reduce } = useMotionPreference();
  useLayoutEffect(() => {
    if (reduce || !ref.current?.animate) return;
    const animation = ref.current.animate(
      [{ opacity: 0.15 }, { opacity: 1 }],
      { duration: 280, easing: "cubic-bezier(0.16, 1, 0.3, 1)" },
    );
    return () => animation.cancel();
  }, [route, reduce]);
  return <div id="main-content" ref={ref}>{children}</div>;
}
