/*
 * Board definition for the LED mini board: an RP2350A with the RM2 radio wired exactly like a
 * Raspberry Pi Pico 2 W (GPIO23 WL_ON, GPIO24 DATA, GPIO25 CS, GPIO29 CLK, LED on WL_GPIO0),
 * 16 MB of flash, four LED outputs on GPIO0-3 and a VIN divider on GPIO26.
 *
 * It is the pico-sdk's boards/pico2_w.h with the flash size raised to 16 MB, so anything built
 * for pico2_w also runs on this board (it just sees 4 MB of flash).
 *
 * SPDX-License-Identifier: BSD-3-Clause
 */

// -----------------------------------------------------
// NOTE: THIS HEADER IS ALSO INCLUDED BY ASSEMBLER SO
//       SHOULD ONLY CONSIST OF PREPROCESSOR DIRECTIVES
// -----------------------------------------------------
// Use with:  set(PICO_BOARD led_mini_board)
//            set(PICO_BOARD_HEADER_DIRS <path to led-mini-board>/firmware/boards)
// (both before pico_sdk_init / project()).

// pico_cmake_set PICO_PLATFORM=rp2350
// pico_cmake_set PICO_CYW43_SUPPORTED = 1

#ifndef _BOARDS_LED_MINI_BOARD_H
#define _BOARDS_LED_MINI_BOARD_H

// For board detection. RASPBERRYPI_PICO2_W is defined too, by the header included below.
#define LED_MINI_BOARD

// --- LED OUTPUTS ---
// OUT1-OUT4 (J3-J6) = GPIO0-3 through a 74AHCT125 at 5 V and 33R. One run of four consecutive
// pins, so one PIO state machine in PicoLEDs' Renderer. Each output's V+ is the board's VIN
// (5 V or 12 V) through a 3.3 A PTC.
#define LED_MINI_BOARD_OUT_FIRST_PIN 0
#define LED_MINI_BOARD_OUT_COUNT 4

// --- SUPPLY SENSE ---
// GPIO26 / ADC0 = VIN x 22k / (100k + 22k). VIN = reading_volts * LED_MINI_BOARD_VIN_SCALE.
#define LED_MINI_BOARD_VIN_SENSE_PIN 26
#define LED_MINI_BOARD_VIN_SENSE_ADC 0
#define LED_MINI_BOARD_VIN_SCALE ((100.0f + 22.0f) / 22.0f)

// --- I2C ---
// I2C0 on the STEMMA QT socket J7, 10k pull-ups on the board. GPIO4/5 are already the Pico 2 W's
// defaults; stated here so the board header says where they go.
#ifndef PICO_DEFAULT_I2C
#define PICO_DEFAULT_I2C 0
#endif
#ifndef PICO_DEFAULT_I2C_SDA_PIN
#define PICO_DEFAULT_I2C_SDA_PIN 4
#endif
#ifndef PICO_DEFAULT_I2C_SCL_PIN
#define PICO_DEFAULT_I2C_SCL_PIN 5
#endif

// --- UART ---
// GPIO0/1 (the Pico default UART0) are LED outputs here. UART1 is on the spare header J8:
// GPIO8 TX, GPIO9 RX. USB stdio is the normal console.
#ifndef PICO_DEFAULT_UART
#define PICO_DEFAULT_UART 1
#endif
#ifndef PICO_DEFAULT_UART_TX_PIN
#define PICO_DEFAULT_UART_TX_PIN 8
#endif
#ifndef PICO_DEFAULT_UART_RX_PIN
#define PICO_DEFAULT_UART_RX_PIN 9
#endif

// --- FLASH ---
// W25Q128JV, 16 MB (the Pico 2 W has 4 MB).
#ifndef PICO_FLASH_SIZE_BYTES
#define PICO_FLASH_SIZE_BYTES (16 * 1024 * 1024)
#endif

// Everything else (radio pins, LED on WL_GPIO0, crystal, flash interface) is the Pico 2 W's.
#include "boards/pico2_w.h"

#endif // _BOARDS_LED_MINI_BOARD_H
