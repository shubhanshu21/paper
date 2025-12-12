import { toast, ToastOptions } from 'react-toastify';

// Simplified toast functions using direct react-toastify calls
export const showSuccessToast = (content: string, options?: ToastOptions): void => {
  toast.success(content, {
    ...options,
    autoClose: 3000,
    hideProgressBar: false,
    closeOnClick: true,
    pauseOnHover: false,
    draggable: false,
  });
};

export const showErrorToast = (content: string, options?: ToastOptions): void => {
  toast.error(content, {
    ...options,
    autoClose: 5000,
    hideProgressBar: false,
    closeOnClick: true,
    pauseOnHover: false,
    draggable: false,
  });
};

export const showInfoToast = (content: string, options?: ToastOptions): void => {
  toast.info(content, {
    ...options,
    autoClose: 3000,
    hideProgressBar: false,
    closeOnClick: true,
    pauseOnHover: false,
    draggable: false,
  });
};

export const showWarningToast = (content: string, options?: ToastOptions): void => {
  toast.warning(content, {
    ...options,
    autoClose: 4000,
    hideProgressBar: false,
    closeOnClick: true,
    pauseOnHover: false,
    draggable: false,
  });
};

// Clear all active toasts
export const dismissAll = (): void => {
  toast.dismiss();
};
