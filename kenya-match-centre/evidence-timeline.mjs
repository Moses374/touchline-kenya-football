import { createApp, h, shallowRef } from "vue";
import { ConfigProvider } from "ant-design-vue";
import { ThoughtChain } from "ant-design-x-vue";

const timelines = new WeakMap();

window.renderTouchlineTimeline = (element, cues, seek) => {
  if (!timelines.has(element)) {
    const items = shallowRef([]);
    createApp({
      render: () => h(ConfigProvider, { theme: { token: {
        colorPrimary: "#146344", colorText: "#142820", colorTextSecondary: "#506559",
        colorBgContainer: "#fff", fontFamily: "Inter, system-ui, sans-serif"
      } } }, { default: () => h(ThoughtChain, { items: items.value }) })
    }).mount(element);
    timelines.set(element, items);
  }
  timelines.get(element).value = cues.map(({ label, time, clock }) => ({
    key: label,
    title: h("button", { type: "button", class: "evidence-cue", onClick: () => seek(time) }, [
      h("span", label), h("time", clock)
    ])
  }));
};
