import { MotionConfig } from "framer-motion";
import { MotionPreference } from "./motion-context";

const fullMotion = { reduced: false, mode: "full" };

export function MotionPreferenceProvider({ children }) {
  return <MotionPreference.Provider value={fullMotion}>
    <MotionConfig reducedMotion="never">{children}</MotionConfig>
  </MotionPreference.Provider>;
}
