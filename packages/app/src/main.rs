#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::{fs, io, path::PathBuf, sync::Mutex};

use tauri::{
    menu::{Menu, MenuItem, PredefinedMenuItem},
    Manager, Url, WebviewUrl,
};

const DEFAULT_ZOOM: f64 = 1.0;
const MIN_ZOOM: f64 = 0.5;
const MAX_ZOOM: f64 = 2.0;
const ZOOM_STEP: f64 = 0.2;

struct ZoomState(Mutex<f64>);

fn main() {
    let config_path = PathBuf::from(std::env::var_os("HOME").expect("HOME must be set"))
        .join(".readcast/config.toml");
    let config = match fs::read_to_string(config_path) {
        Ok(contents) => contents,
        Err(error) if error.kind() == io::ErrorKind::NotFound => String::new(),
        Err(error) => panic!("Could not read Readcast configuration: {error}"),
    };
    let url = readcast_url(&config).expect("Invalid Readcast web configuration");
    let mut context = tauri::generate_context!();
    for window in &mut context.config_mut().app.windows {
        window.url = WebviewUrl::External(url.clone());
    }

    tauri::Builder::default()
        .manage(ZoomState(Mutex::new(DEFAULT_ZOOM)))
        .menu(|app| {
            let reload = MenuItem::with_id(app, "reload", "Reload", true, Some("CmdOrCtrl+R"))?;
            let zoom_in = MenuItem::with_id(app, "zoom_in", "Zoom In", true, Some("CmdOrCtrl+="))?;
            let zoom_out =
                MenuItem::with_id(app, "zoom_out", "Zoom Out", true, Some("CmdOrCtrl+-"))?;
            let actual_size =
                MenuItem::with_id(app, "actual_size", "Actual Size", true, Some("CmdOrCtrl+0"))?;
            let reload_separator = PredefinedMenuItem::separator(app)?;
            let zoom_separator = PredefinedMenuItem::separator(app)?;
            let menu = Menu::default(app)?;
            let view = menu
                .items()?
                .into_iter()
                .filter_map(|item| item.as_submenu().cloned())
                .find(|submenu| submenu.text().is_ok_and(|text| text == "View"))
                .expect("Tauri's default macOS menu must contain View");
            view.prepend_items(&[
                &reload,
                &reload_separator,
                &zoom_in,
                &zoom_out,
                &actual_size,
                &zoom_separator,
            ])?;
            Ok(menu)
        })
        .on_menu_event(|app, event| {
            if event.id() == "reload" {
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.reload();
                }
                return;
            }

            let action = if event.id() == "actual_size" {
                Some(ZoomAction::Reset)
            } else if event.id() == "zoom_in" {
                Some(ZoomAction::In)
            } else if event.id() == "zoom_out" {
                Some(ZoomAction::Out)
            } else {
                None
            };

            if let Some(action) = action {
                let state = app.state::<ZoomState>();
                let mut zoom = state.0.lock().expect("zoom state lock poisoned");
                *zoom = adjusted_zoom(*zoom, action);
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.set_zoom(*zoom);
                }
            }
        })
        .run(context)
        .expect("error while running tauri application");
}

fn readcast_url(contents: &str) -> Result<Url, Box<dyn std::error::Error>> {
    let config: toml::Value = toml::from_str(contents)?;
    let web = config.get("web");
    let host = web
        .and_then(|web| web.get("host"))
        .and_then(toml::Value::as_str)
        .unwrap_or("127.0.0.1");
    let port = web
        .and_then(|web| web.get("port"))
        .and_then(toml::Value::as_integer)
        .unwrap_or(43827);
    let port = u16::try_from(port)?;
    if port == 0 {
        return Err("Readcast port must be between 1 and 65535".into());
    }
    let mut url = Url::parse("http://127.0.0.1:43827")?;
    url.set_host(Some(host))?;
    url.set_port(Some(port))
        .map_err(|_| "Invalid Readcast port")?;
    Ok(url)
}

#[derive(Clone, Copy)]
enum ZoomAction {
    In,
    Out,
    Reset,
}

fn adjusted_zoom(current: f64, action: ZoomAction) -> f64 {
    match action {
        ZoomAction::In => (current + ZOOM_STEP).min(MAX_ZOOM),
        ZoomAction::Out => (current - ZOOM_STEP).max(MIN_ZOOM),
        ZoomAction::Reset => DEFAULT_ZOOM,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn readcast_endpoint_uses_configured_host_and_port() {
        assert_eq!(
            readcast_url("").unwrap().as_str(),
            "http://127.0.0.1:43827/"
        );
        assert_eq!(
            readcast_url("[web]\nhost = 'localhost'\nport = 32123\n")
                .unwrap()
                .as_str(),
            "http://localhost:32123/"
        );
        assert_eq!(
            readcast_url("[web]\nport = 8765\n").unwrap().as_str(),
            "http://127.0.0.1:8765/"
        );
    }

    #[test]
    fn readcast_endpoint_rejects_invalid_config_and_ports() {
        assert!(readcast_url("not valid toml").is_err());
        for port in [0, -1, 65536] {
            assert!(readcast_url(&format!("[web]\nport = {port}\n")).is_err());
        }
    }

    #[test]
    fn zoom_steps_reset_and_clamp() {
        assert!((adjusted_zoom(1.0, ZoomAction::In) - 1.2).abs() < f64::EPSILON);
        assert!((adjusted_zoom(1.0, ZoomAction::Out) - 0.8).abs() < f64::EPSILON);
        assert_eq!(adjusted_zoom(1.8, ZoomAction::Reset), DEFAULT_ZOOM);
        assert_eq!(adjusted_zoom(MAX_ZOOM, ZoomAction::In), MAX_ZOOM);
        assert_eq!(adjusted_zoom(MIN_ZOOM, ZoomAction::Out), MIN_ZOOM);
    }
}
