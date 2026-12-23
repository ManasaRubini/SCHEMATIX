import { createContext, useCallback, useState } from "react";

export const ToastContext = createContext(null);

let toastIdCounter = 0;

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const addToast = useCallback(
    ({ title, message, type = "info", duration = 4500 }) => {
      const id = ++toastIdCounter;
      setToasts((prev) => [...prev, { id, title, message, type }]);
      if (duration > 0) {
        window.setTimeout(() => removeToast(id), duration);
      }
      return id;
    },
    [removeToast]
  );

  const toast = {
    success: (message, title = "Success") => addToast({ title, message, type: "success" }),
    error: (message, title = "Error") => addToast({ title, message, type: "error", duration: 6000 }),
    info: (message, title = "Notice") => addToast({ title, message, type: "info" }),
    warning: (message, title = "Warning") => addToast({ title, message, type: "warning", duration: 5500 }),
  };

  return (
    <ToastContext.Provider value={{ toasts, removeToast, toast }}>
      {children}
    </ToastContext.Provider>
  );
}
