import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "./api";
import { useApp } from "./app-context";
import { blankAddress } from "./resources";

export function savedShippingAddress(profile) {
  const saved = profile.default_shipping_address || {};
  return {
    ...blankAddress,
    ...saved,
    full_name: saved.full_name || profile.full_name || "",
    phone_number: saved.phone_number || profile.phone_number || "",
  };
}

export function useCheckoutProfile() {
  const { token } = useApp();
  const request = useRef(null);
  const [state, setState] = useState({ profile: null, loading: true, error: "" });
  const load = useCallback(() => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    api.get("/users/profile", { signal: controller.signal })
      .then(response => {
        if (!controller.signal.aborted) setState({ profile: response.data.data, loading: false, error: "" });
      })
      .catch(error => {
        if (!controller.signal.aborted) setState(previous => ({ ...previous, loading: false, error: errorMessage(error) }));
      });
  }, []);
  const reload = useCallback(() => {
    setState(previous => ({ ...previous, loading: true, error: "" }));
    load();
  }, [load]);
  useEffect(() => {
    load();
    const visible = () => { if (document.visibilityState === "visible") reload(); };
    window.addEventListener("focus", reload);
    window.addEventListener("pcmaker:profile-updated", reload);
    document.addEventListener("visibilitychange", visible);
    return () => {
      request.current?.abort();
      window.removeEventListener("focus", reload);
      window.removeEventListener("pcmaker:profile-updated", reload);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [token, load, reload]);
  return { ...state, reload };
}
