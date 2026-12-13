import type { SimpleIcon } from "simple-icons";

export type Mark = Pick<SimpleIcon, "title" | "hex" | "path">;

export const AWS: Mark = {
  title: "AWS",
  hex: "FF9900",
  path: "M7 18.5a5 5 0 0 1-.62-9.96A6 6 0 0 1 17.9 8.6 4.95 4.95 0 0 1 17.5 18.5zM4 20.2c5.1 2.4 10.9 2.4 16 0l.6 1.2c-5.5 2.7-11.7 2.7-17.2 0z",
};

export const AWS_LAMBDA: Mark = {
  title: "AWS Lambda",
  hex: "FF9900",
  path: "M4 22l6.1-12.3L8.6 6.6H5.5V2.5h5.7l7.3 15.4H21V22h-5.1l-4-8.6L8.4 22z",
};

export const AWS_AMPLIFY: Mark = {
  title: "AWS Amplify",
  hex: "FF9900",
  path: "M12 2.5 22.5 21.5h-21zm0 5.3L6.3 18.3h11.4z",
};

export const AWS_SSM: Mark = {
  title: "AWS SSM Parameter Store",
  hex: "E7157B",
  path: "M15 2.5a6.5 6.5 0 0 0-6.2 8.47L2.5 17.3v4.2h4.2v-2.2h2.2v-2.2h2.2l1.47-1.47A6.5 6.5 0 1 0 15 2.5zm1.9 3a1.9 1.9 0 1 1 0 3.8 1.9 1.9 0 0 1 0-3.8z",
};
