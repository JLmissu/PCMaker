import { createContext, useContext } from "react";

export const MotionPreference = createContext(null);
export function useMotionPreference() { return useContext(MotionPreference); }
