import { Modal } from "./Modal";

export function ConfirmDeleteModal({
  isOpen,
  onClose,
  onConfirm,
  title = "Delete Project",
  itemName,
  submitting = false,
}) {
  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description="This action cannot be undone."
      maxWidth="max-w-md"
    >
      <p className="text-sm text-slate-600 dark:text-slate-300">
        Are you sure you want to permanently delete{" "}
        <span className="font-semibold text-slate-900 dark:text-slate-100">{itemName}</span>? All
        associated metadata, schema versions, and analysis records will be removed.
      </p>
      <div className="mt-6 flex justify-end gap-2.5">
        <button type="button" onClick={onClose} className="btn-secondary" disabled={submitting}>
          Cancel
        </button>
        <button type="button" onClick={onConfirm} className="btn-danger" disabled={submitting}>
          {submitting ? "Deleting..." : "Delete Project"}
        </button>
      </div>
    </Modal>
  );
}
