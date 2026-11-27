/**
 * 系统提示词模板：整段提示词来自同目录 system-prompt.md。
 *
 * 模板占位符用双花括号（单行书写，整块替换，删掉或用 <!-- --> 注释掉即不出现该块）：
 *   {{preamble}}  {{tools}}  {{rules}}  {{docs}}  {{addendum}}  {{project_context}}
 *   {{skills}}（全部已加载技能）  {{package_skills}}（只列本包技能）——同一段，二选一
 * 各段由 pi 自己的 buildSystemPromptSections 生成，所以全部启用时逐段等于 pi 的默认提示词
 * （{{package_skills}} 除外，它是按包根过滤后的 {{skills}}）。
 * preamble 是 pi 里唯一不带标签的段，其余渲染成 pi 风格的 XML 块。
 * <cwd> 由 pi 无条件追加在末尾，没有对应占位符。
 */

import { readFileSync } from "node:fs";
import { join, resolve, sep } from "node:path";
import { pathToFileURL } from "node:url";
import {
	getPackageDir,
	type BuildSystemPromptOptions,
	type ExtensionAPI,
	type Skill,
} from "@earendil-works/pi-coding-agent";

// 扩展由 jiti 以 CJS 语义加载：__dirname 可用，import.meta.url 不可用。
const PROMPT_FILE = join(__dirname, "system-prompt.md");
const PLACEHOLDER =
	/\{\{(preamble|tools|rules|docs|addendum|project_context|package_skills|skills)\}\}/g;
const COMMENT = /<!--[\s\S]*?-->/g;
const PACKAGE_ROOT = resolve(__dirname, "..");

type BuildSections = (options: BuildSystemPromptOptions) => Record<string, string>;

let builder: Promise<BuildSections> | undefined;

/**
 * pi 的包出口只给了 BuildSystemPromptOptions，没有导出 buildSystemPromptSections，
 * 所以按包内路径动态加载它自己的实现：段落内容与默认提示词同源，pi 升级自动跟随。
 */
function sectionBuilder(): Promise<BuildSections> {
	const entry = join(getPackageDir(), "dist/core/system-prompt.js");
	builder ??= import(pathToFileURL(entry).href).then(
		(mod: { buildSystemPromptSections?: BuildSections }) => {
			const build = mod.buildSystemPromptSections;
			if (!build) {
				throw new Error(`缺少导出 buildSystemPromptSections：${entry}`);
			}
			return build;
		},
	);
	return builder;
}

/** 每轮读取，改完 markdown 立即生效，不需要 /reload。 */
function readTemplate(): string {
	let raw: string;
	try {
		raw = readFileSync(PROMPT_FILE, "utf-8");
	} catch (error) {
		throw new Error(`无法读取模板：${PROMPT_FILE}`, { cause: error });
	}
	const body = raw.replace(COMMENT, "");
	if (!body.trim()) {
		throw new Error(
			raw.trim()
				? `去掉 HTML 注释后模板没有正文：${PROMPT_FILE}`
				: `模板是空文件：${PROMPT_FILE}`,
		);
	}
	return (body === raw ? body : body.replace(/\n{3,}/g, "\n\n")).trim();
}

/** 路径比较统一解析后再比；Windows 盘符大小写不稳定，一并小写。 */
function comparable(path: string): string {
	const resolved = resolve(path);
	return process.platform === "win32" ? resolved.toLowerCase() : resolved;
}

/**
 * 只保留本包自带的技能。技能清单进的是 preamble，装在同一会话里的第三方技能包
 * （用户级 ~/.pi/skills、其他 pi 包）不应该挤进这个守秘人上下文，但仍可用 /skill:name 手动调用。
 */
function packageSkills(skills: Skill[]): Skill[] {
	const root = comparable(PACKAGE_ROOT) + sep;
	return skills.filter((skill) => comparable(skill.filePath).startsWith(root));
}

/** 摘掉自己的 customPrompt，让 pi 按默认逻辑生成各段，保证内容与默认提示词同源。 */
function nativeSections(options: BuildSystemPromptOptions, build: BuildSections): Record<string, string> {
	return build({ ...options, customPrompt: undefined, forceSystemPrompt: undefined, sections: {} });
}

/** {{package_skills}} 只在模板用到时才多渲染一遍，{{skills}} 始终是 pi 原生的全部技能。 */
function sectionsFor(
	options: BuildSystemPromptOptions,
	build: BuildSections,
	template: string,
): Record<string, string> {
	const sections = nativeSections(options, build);
	if (!template.includes("{{package_skills}}")) return sections;
	const scoped = nativeSections({ ...options, skills: packageSkills(options.skills) }, build);
	return { ...sections, package_skills: scoped.skills ?? "" };
}

function fillTemplate(template: string, sections: Record<string, string>): string {
	return template
		.replace(PLACEHOLDER, (_match, tag: string) => sections[tag] ?? "")
		.replace(/\n{3,}/g, "\n\n");
}

export default function cocSystemPrompt(pi: ExtensionAPI) {
	pi.on("before_agent_start", async (event) => {
		const options = event.systemPromptOptions;
		const build = await sectionBuilder();

		// 必须先渲染：清空 options 后 sectionsFor 就拿不到 project_context 与 skills 的内容。
		const template = readTemplate();
		const filled = fillTemplate(template, sectionsFor(options, build, template)).trim();
		if (!filled) {
			throw new Error(`模板只有占位符且全部为空：${PROMPT_FILE}`);
		}

		options.contextFiles = [];
		options.skills = [];
		options.appendSystemPrompt = "";

		// customPrompt 替换 preamble，并连带吃掉 pi 的 <tools>/<rules>/<docs>。
		options.customPrompt = filled;
	});
}