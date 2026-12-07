// What an admin form's server action sends back when it can't save.
export type FormState = {
  message?: string;
  ok?: boolean;
  fieldErrors?: Record<string, string[] | undefined>;
  // The submitted text values, so the form can show them again after an error.
  values?: Record<string, string>;
};

export const textValues = (formData: FormData) =>
  Object.fromEntries([...formData.entries()].filter(([, value]) => typeof value === "string")) as Record<string, string>;
