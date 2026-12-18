using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Celeste;
using Monocle;

namespace Celeste.Mod.PublicMapLauncher;

public sealed class PublicMapLauncherModule : EverestModule
{
    private const string FallbackTargetSID = "AcornCollab/0-Lobbies/tree";
    private static readonly string TargetSID = FindTargetSID();
    private static bool launchQueued;

    private static string FindTargetSID()
    {
        AssemblyMetadataAttribute metadata = typeof(PublicMapLauncherModule)
            .Assembly.GetCustomAttributes<AssemblyMetadataAttribute>()
            .FirstOrDefault(attribute => attribute.Key == "PublicMapLauncher.MapSID");
        return String.IsNullOrWhiteSpace(metadata?.Value) ? FallbackTargetSID : metadata.Value;
    }

    public override void Load()
    {
        Everest.Events.MainMenu.OnCreateButtons += OnCreateButtons;
    }

    public override void Unload()
    {
        Everest.Events.MainMenu.OnCreateButtons -= OnCreateButtons;
        launchQueued = false;
    }

    private static void OnCreateButtons(OuiMainMenu menu, List<MenuButton> buttons)
    {
        if (launchQueued)
            return;

        AreaData target = AreaDataExt.Get(TargetSID);
        if (target == null)
        {
            Logger.Warn("PublicMapLauncher", $"Map SID '{TargetSID}' was not available to start.");
            return;
        }

        launchQueued = true;
        AreaKey area = AreaKeyExt.SetSID(new AreaKey(target.ID, AreaMode.Normal), TargetSID);
        menu.Scene.Add(new StartMapEntity(area, TargetSID));
    }

    private sealed class StartMapEntity : Entity
    {
        private readonly AreaKey area;
        private readonly string sid;
        private int framesRemaining = 30;

        public StartMapEntity(AreaKey area, string sid)
        {
            this.area = area;
            this.sid = sid;
        }

        public override void Update()
        {
            base.Update();
            if (--framesRemaining > 0)
                return;

            RemoveSelf();
            Logger.Info("PublicMapLauncher", $"Starting custom map {sid}.");
            if (SaveData.Instance == null)
            {
                Logger.Info("PublicMapLauncher", "No Celeste save is active. Opening the shared debug save for this map.");
                SaveData.InitializeDebugMode(true);
            }

            try
            {
                new FadeWipe(Scene, false, () =>
                {
                    Logger.Info("PublicMapLauncher", $"Entering custom map {sid}.");
                    LevelEnter.Go(new Session(area), false);
                    Logger.Info("PublicMapLauncher", $"LevelEnter.Go returned for {sid}.");
                });
            }
            catch (Exception exception)
            {
                Logger.Error("PublicMapLauncher", $"Could not enter custom map {sid}.");
                Logger.LogDetailed(exception, "PublicMapLauncher");
                throw;
            }
        }
    }
}
