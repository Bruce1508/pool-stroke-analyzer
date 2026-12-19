declare module "*.vue" {
  import type { DefineComponent } from "vue";
  const component: DefineComponent<object, object, unknown>;
  export default component;
}

declare module "virtual:export-validator" {
  import type { ErrorObject } from "ajv";
  export const validate: ((data: unknown) => boolean) & { errors?: ErrorObject[] | null };
}
