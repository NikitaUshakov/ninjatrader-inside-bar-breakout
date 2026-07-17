#region Using declarations
using System;
using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Windows.Media;
using NinjaTrader.Cbi;
using NinjaTrader.Gui.Tools;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.DrawingTools;
#endregion

// Detects the 2-bar failed-breakout pattern described in the spec:
//   Short: bar 1 closes up, bar 2 breaks bar 1's high but closes back inside
//          bar 1's range -> trigger = bar 2 low, structural target = bar 1 low.
//   Long:  bar 1 closes down, bar 2 breaks bar 1's low but closes back inside
//          bar 1's range -> trigger = bar 2 high, structural target = bar 1 high.
// The pattern-matching rules mirror validate/pattern_logic.py bar for bar; that
// module has a pytest suite covering the cases below since NinjaScript itself
// can only be exercised inside the NinjaTrader 8 desktop app.
namespace NinjaTrader.NinjaScript.Indicators
{
    public class InsideBarBreakoutSignal : Indicator
    {
        private enum SetupSide
        {
            None,
            Short,
            Long
        }

        private SetupSide activeSide = SetupSide.None;
        private bool triggered = false;
        private int setupBarIndex = -1; // bars-ago index (as CurrentBar) of the setup's bar2, used for unique tags

        private double triggerPrice;
        private double structuralTarget;
        private double riskStop;
        private double riskPerUnit;
        private double target1R;
        private double target1_5R;

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Description = "Flags the 2-bar failed-breakout reversal pattern (short and long) " +
                              "with trigger, structural target and 1R/1.5R lines, plus sound/chart alerts.";
                Name = "InsideBarBreakoutSignal";
                Calculate = Calculate.OnBarClose;
                IsOverlay = true;
                DisplayInDataBox = true;
                DrawOnPricePanel = true;
                PaintPriceMarkers = true;
                IsSuspendedWhileInactive = true;

                ShortColor = Brushes.Red;
                LongColor = Brushes.Lime;
                TargetColor = Brushes.Yellow;
                LineWidth = 2;
                AlertSoundFile = NinjaTrader.Core.Globals.InstallDir + @"\sounds\Alert1.wav";
                EnableAlerts = true;
            }
            else if (State == State.Configure)
            {
            }
        }

        protected override void OnBarUpdate()
        {
            if (CurrentBar < 2)
                return;

            // --- 1. Manage the currently active setup (rules 5, 6, 8) ---
            if (activeSide != SetupSide.None)
            {
                if (!triggered)
                {
                    bool brokeTrigger = (activeSide == SetupSide.Short && Low[0] <= triggerPrice)
                                      || (activeSide == SetupSide.Long && High[0] >= triggerPrice);

                    if (brokeTrigger)
                    {
                        triggered = true;

                        if (EnableAlerts)
                        {
                            string side = activeSide == SetupSide.Short ? "SHORT" : "LONG";
                            Alert("IBB-Entry-" + setupBarIndex, Priority.High,
                                  side + " entry triggered at " + triggerPrice.ToString("F2"),
                                  AlertSoundFile, 30, Brushes.White,
                                  activeSide == SetupSide.Short ? Brushes.Red : Brushes.Green);
                        }
                    }
                }
                else
                {
                    bool hitTarget = (activeSide == SetupSide.Short && Low[0] <= structuralTarget)
                                   || (activeSide == SetupSide.Long && High[0] >= structuralTarget);

                    if (hitTarget)
                    {
                        RemoveDrawObject("IBB-Trigger-" + setupBarIndex);
                        RemoveDrawObject("IBB-Target-" + setupBarIndex);
                        RemoveDrawObject("IBB-R1-" + setupBarIndex);
                        RemoveDrawObject("IBB-R15-" + setupBarIndex);
                        activeSide = SetupSide.None;
                        triggered = false;
                    }
                }
            }

            // --- 2. Look for a new setup on the just-closed 2-bar pair (rules 1-4, 7, 9) ---
            double bar1Open = Open[1];
            double bar1High = High[1];
            double bar1Low = Low[1];
            double bar1Close = Close[1];

            double bar2High = High[0];
            double bar2Low = Low[0];
            double bar2Close = Close[0];

            bool isShortSetup = bar1Close > bar1Open
                              && bar2High > bar1High
                              && bar2Close >= bar1Low && bar2Close <= bar1High;

            bool isLongSetup = bar1Close < bar1Open
                             && bar2Low < bar1Low
                             && bar2Close >= bar1Low && bar2Close <= bar1High;

            if (isShortSetup || isLongSetup)
            {
                // rule 5/8: a fresh setup cancels whatever was still armed
                if (activeSide != SetupSide.None)
                {
                    RemoveDrawObject("IBB-Trigger-" + setupBarIndex);
                    RemoveDrawObject("IBB-Target-" + setupBarIndex);
                    RemoveDrawObject("IBB-R1-" + setupBarIndex);
                    RemoveDrawObject("IBB-R15-" + setupBarIndex);
                }

                double r = bar2High - bar2Low;
                setupBarIndex = CurrentBar;
                triggered = false;

                if (isShortSetup)
                {
                    activeSide = SetupSide.Short;
                    triggerPrice = bar2Low;
                    structuralTarget = bar1Low;
                    riskStop = bar2High;
                    riskPerUnit = r;
                    target1R = bar2Low - r;
                    target1_5R = bar2Low - 1.5 * r;
                }
                else
                {
                    activeSide = SetupSide.Long;
                    triggerPrice = bar2High;
                    structuralTarget = bar1High;
                    riskStop = bar2Low;
                    riskPerUnit = r;
                    target1R = bar2High + r;
                    target1_5R = bar2High + 1.5 * r;
                }

                Brush lineColor = activeSide == SetupSide.Short ? ShortColor : LongColor;

                Draw.Line(this, "IBB-Trigger-" + setupBarIndex, false, 0, triggerPrice, -20, triggerPrice,
                           lineColor, DashStyleHelper.Solid, LineWidth);
                Draw.Line(this, "IBB-Target-" + setupBarIndex, false, 0, structuralTarget, -20, structuralTarget,
                           TargetColor, DashStyleHelper.Solid, LineWidth);
                Draw.Line(this, "IBB-R1-" + setupBarIndex, false, 0, target1R, -20, target1R,
                           lineColor, DashStyleHelper.Dash, 1);
                Draw.Line(this, "IBB-R15-" + setupBarIndex, false, 0, target1_5R, -20, target1_5R,
                           lineColor, DashStyleHelper.Dash, 1);

                if (EnableAlerts)
                {
                    string side = activeSide == SetupSide.Short ? "SHORT" : "LONG";
                    Alert("IBB-Setup-" + setupBarIndex, Priority.Medium,
                          side + " setup armed, trigger " + triggerPrice.ToString("F2") +
                          " / target " + structuralTarget.ToString("F2"),
                          AlertSoundFile, 30, Brushes.White, Brushes.DarkSlateGray);
                }
            }
        }

        #region Properties
        [NinjaScriptProperty]
        [Display(Name = "Short trigger/target color", Order = 1, GroupName = "Parameters")]
        public Brush ShortColor { get; set; }

        [Browsable(false)]
        public string ShortColorSerialize { get { return Serialize.BrushToString(ShortColor); } set { ShortColor = Serialize.StringToBrush(value); } }

        [NinjaScriptProperty]
        [Display(Name = "Long trigger/target color", Order = 2, GroupName = "Parameters")]
        public Brush LongColor { get; set; }

        [Browsable(false)]
        public string LongColorSerialize { get { return Serialize.BrushToString(LongColor); } set { LongColor = Serialize.StringToBrush(value); } }

        [NinjaScriptProperty]
        [Display(Name = "Structural target color", Order = 3, GroupName = "Parameters")]
        public Brush TargetColor { get; set; }

        [Browsable(false)]
        public string TargetColorSerialize { get { return Serialize.BrushToString(TargetColor); } set { TargetColor = Serialize.StringToBrush(value); } }

        [NinjaScriptProperty]
        [Range(1, 5)]
        [Display(Name = "Line width", Order = 4, GroupName = "Parameters")]
        public int LineWidth { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Enable sound/chart alerts", Order = 5, GroupName = "Parameters")]
        public bool EnableAlerts { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Alert sound file", Order = 6, GroupName = "Parameters")]
        public string AlertSoundFile { get; set; }
        #endregion
    }
}
