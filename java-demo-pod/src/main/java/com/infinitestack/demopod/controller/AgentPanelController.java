package com.infinitestack.demopod.controller;

import java.util.Locale;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;

/** The pages: isp-index (the panel) and isp-status, the two the IS requires. */
@Controller
@RequestMapping("${infinitestack.plugin.base-path}")
public class AgentPanelController {

    @Value("${infinitestack.plugin.base-path}")
    private String pluginBasePath;

    @Value("${infinitestack.plugin.assets-path}")
    private String pluginAssetsPath;

    @GetMapping({"", "/"})
    public String index(Model model, Locale locale) {
        // Plain strings for the template: in the native image, SpEL cannot read JDK objects such
        // as Locale by reflection (#locale.language fails there, and only there).
        model.addAttribute("lang", locale.getLanguage());
        model.addAttribute("pluginBasePath", pluginBasePath);
        model.addAttribute("pluginAssetsPath", pluginAssetsPath);
        return "isp-index";
    }

    @GetMapping("/status")
    public String status(Model model, Locale locale) {
        model.addAttribute("lang", locale.getLanguage());
        model.addAttribute("pluginBasePath", pluginBasePath);
        return "isp-status";
    }
}
