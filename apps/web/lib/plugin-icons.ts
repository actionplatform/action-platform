import {
  siBetterstack,
  siBitbucket,
  siBuildkite,
  siCircleci,
  siDatadog,
  siDiscord,
  siDocker,
  siDrone,
  siFlydotio,
  siGithub,
  siGitlab,
  siGooglecloud,
  siGrafana,
  siJenkins,
  siKubernetes,
  siNewrelic,
  siPrometheus,
  siRender,
  siSentry,
  siUptimekuma,
  siVault,
  siVercel,
} from "simple-icons";
import { AWS, AWS_AMPLIFY, AWS_LAMBDA, AWS_SSM, type Mark } from "@/components/ui/brand-marks";

const EXACT: Record<string, Mark> = {
  "aws-lambda": AWS_LAMBDA,
  "aws-amplify": AWS_AMPLIFY,
  "aws-ssm": AWS_SSM,
};

const TOKENS: [RegExp, Mark][] = [
  [/lambda/, AWS_LAMBDA],
  [/amplify/, AWS_AMPLIFY],
  [/ssm|parameter-store/, AWS_SSM],
  [/aws/, AWS],
  [/jenkins/, siJenkins],
  [/sentry/, siSentry],
  [/docker/, siDocker],
  [/github/, siGithub],
  [/gitlab/, siGitlab],
  [/bitbucket/, siBitbucket],
  [/vault/, siVault],
  [/kubernetes|k8s/, siKubernetes],
  [/circleci/, siCircleci],
  [/buildkite/, siBuildkite],
  [/drone/, siDrone],
  [/datadog/, siDatadog],
  [/grafana|loki|tempo|pyroscope/, siGrafana],
  [/prometheus/, siPrometheus],
  [/newrelic/, siNewrelic],
  [/betterstack/, siBetterstack],
  [/uptime/, siUptimekuma],
  [/vercel/, siVercel],
  [/render/, siRender],
  [/fly/, siFlydotio],
  [/cloud-run|gcp|google/, siGooglecloud],
  [/discord/, siDiscord],
];

export function pluginIcon(slug: string): Mark | undefined {
  return EXACT[slug] ?? TOKENS.find(([pattern]) => pattern.test(slug))?.[1];
}
